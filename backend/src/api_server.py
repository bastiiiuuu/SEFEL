"""Central service. Private listener; publish only behind a trusted HTTPS proxy.

The SQLite backend is provided for isolated protocol/regression tests. A production
database factory can be supplied without exposing its connection to desktop clients.
"""
import argparse
import hashlib
import inspect
import ipaddress
import json
import logging
import re
import os
from logging.handlers import RotatingFileHandler
import secrets
import sqlite3
import threading
import tempfile
import time
from collections import deque
from pathlib import Path
from contextlib import contextmanager

from fastapi import FastAPI,Request,Response,HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field,ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware
from core import Store, StoreBusyError, BudgetRevisionConflict, LOCKOUT_SECONDS, VERSION, now
from wire import encode,decode
from admin_totp import ADMIN_ROLES, SCHEMA as TOTP_SCHEMA, allow_factor_attempt, consume_factor
from backup_monitoring import backup_metric
from financial_idempotency import financial_key, FinancialKeyConflict, FinancialConfirmationError

ACADEMIC_READS='apus item_apus apu_items apu_breakdown apu_template_cost commitments'
ACADEMIC_WRITES='save_apu link_apu unlink_apu set_apu_component remove_apu_component add_commitment close_commitment'
ALLOWED=frozenset('allowed role budget_summaries resources save_resource items save_item breakdown apu_cost set_component remove_component budgets budget lines total save_budget add_line remove_line issue customer_document document_bytes projects mark_sent advance_project cost_summary set_allocations expenses add_expense void_expense contacts save_contact set_supplier company save_company accounts create_account block_account unblock_account security_events'.split())
ALLOWED=ALLOWED | frozenset((ACADEMIC_READS+' '+ACADEMIC_WRITES).split())
BUDGET_WRITES = frozenset(('save_budget', 'add_line', 'remove_line', 'issue', 'issue_classified', 'issue_classified_with_validity', 'set_budget_sale_pricing', 'set_budget_component_tax', 'set_budget_component_category'))
ALLOWED = ALLOWED | {'budget_sale_pricing', 'set_budget_sale_pricing', 'budget_tax_components', 'set_budget_component_tax', 'set_budget_component_category', 'issue_classified', 'issue_classified_with_validity'}
ALLOWED = ALLOWED | {'quote_validity_days', 'quote_validity', 'expiring_quotes'}
ALLOWED = ALLOWED | {'global_search', 'active_project_financials', 'project_log', 'add_project_log_entry', 'project_progress', 'project_progress_history', 'add_project_progress'}
ALLOWED = ALLOWED | {'duplicate_budget', 'review_expense', 'client_capabilities', 'create_budget_revision', 'budget_revision_history'}
EXTRA=frozenset(('backup','revision','ip_blocks','block_ip','unblock_ip','load_demo','session_policy','set_session_policy','active_sessions','revoke_session','system_metrics'))
WRITES=frozenset('save_resource save_item set_component remove_component save_budget add_line remove_line issue mark_sent advance_project set_allocations add_expense void_expense save_contact set_supplier save_company create_account block_account unblock_account block_ip unblock_ip load_demo set_session_policy revoke_session'.split())
WRITES=WRITES | frozenset(ACADEMIC_WRITES.split())
WRITES = WRITES | {'duplicate_budget', 'review_expense', 'add_project_log_entry', 'create_budget_revision', 'add_project_progress'}
ALLOWED = ALLOWED | {'supplier_offers', 'supplier_offer_impact', 'resource_price_changes', 'record_supplier_offer', 'apply_supplier_offer'}
WRITES = WRITES | {'record_supplier_offer', 'apply_supplier_offer'}
ALLOWED = ALLOWED | {'worker_records', 'authorize_worker', 'review_worker', 'has_installation_owner', 'set_project_assignment', 'project_assignments', 'project_assignment_ids', 'price_references', 'evaluate_price_impact', 'record_price_reference', 'issue_password_reset'}
WRITES = WRITES | {'authorize_worker', 'review_worker', 'set_project_assignment', 'record_price_reference', 'issue_password_reset'}
ALLOWED = ALLOWED | {'project_budget_links', 'link_project_budget', 'budget_project'}
WRITES = WRITES | {'link_project_budget'}
ALLOWED = ALLOWED | {'create_project', 'assign_project_budget'}
WRITES = WRITES | {'create_project', 'assign_project_budget'}
ALLOWED = ALLOWED | {'delete_draft_budget'}
WRITES = WRITES | {'delete_draft_budget'}
ALLOWED = ALLOWED | {'remove_catalog_record'}
WRITES = WRITES | {'remove_catalog_record'}
WRITES = WRITES | {'set_budget_sale_pricing', 'set_budget_component_tax', 'set_budget_component_category', 'issue_classified', 'issue_classified_with_validity'}
ALLOWED = ALLOWED | {'search_sodimac_references', 'project_budget_items'}
BODY_LIMIT=65_536
DEFAULT_IDLE_SECONDS = 900
MIN_IDLE_SECONDS = 300
MAX_IDLE_SECONDS = 1800
ABSOLUTE_SESSION_SECONDS = 1800


@contextmanager
def state_connection(path):
    db=sqlite3.connect(path)
    try:
        with db:yield db
    finally:db.close()


class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=60)
    password:str=Field(max_length=128)
    second_factor: str | None = Field(default=None, max_length=32)


class Call(BaseModel):
    model_config=ConfigDict(extra='forbid')
    method:str=Field(max_length=40)
    args:list=Field(default_factory=list,max_length=15)
    kwargs:dict=Field(default_factory=dict,max_length=15)


class PasswordReset(BaseModel):
    model_config = ConfigDict(extra='forbid')
    code: str = Field(max_length=128)
    new_password: str = Field(max_length=128)


class WorkerRegistration(BaseModel):
    model_config = ConfigDict(extra='forbid')
    rut: str = Field(max_length=15)
    invitation: str | None = Field(default=None, min_length=32, max_length=80)
    first_name: str = Field(max_length=100)
    last_name: str = Field(max_length=100)
    email: str = Field(max_length=180)
    password: str = Field(max_length=128)


def create_app(database_path,state_path,*,store_factory=None,trusted_hosts=('127.0.0.1','localhost'),clock=time.time, development=False, automatic_codes=False, totp_cipher=None):
    database_path=Path(database_path);state_path=Path(state_path)
    state_path.parent.mkdir(parents=True,exist_ok=True)
    lock=threading.RLock()
    login_gate=threading.Lock()
    login_attempts={}
    global_login_attempts=deque()
    registrations=deque()
    with state_connection(state_path) as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,account TEXT NOT NULL,expires REAL NOT NULL);
          CREATE TABLE IF NOT EXISTS ip_attempts(ip TEXT PRIMARY KEY,failures INTEGER NOT NULL DEFAULT 0,until REAL NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS session_settings(id INTEGER PRIMARY KEY CHECK(id=1),idle_seconds INTEGER NOT NULL DEFAULT 900);''')
        db.executescript(TOTP_SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        cols = {row[1] for row in db.execute('PRAGMA table_info(sessions)')}
        if 'second_factor' not in cols:
            db.execute('ALTER TABLE sessions ADD COLUMN second_factor INTEGER NOT NULL DEFAULT 0')
        if 'auth_epoch' not in cols:
            db.execute('ALTER TABLE sessions ADD COLUMN auth_epoch INTEGER NOT NULL DEFAULT 0')
        if 'absolute_expires' not in cols:
            db.execute('ALTER TABLE sessions ADD COLUMN absolute_expires REAL NOT NULL DEFAULT 0')
        if 'last_activity' not in cols:
            db.execute('ALTER TABLE sessions ADD COLUMN last_activity REAL NOT NULL DEFAULT 0')
        if 'device' not in cols:
            db.execute("ALTER TABLE sessions ADD COLUMN device TEXT NOT NULL DEFAULT ''")
        # Legacy sessions do not store their creation time. Preserve their remaining
        # lifetime without letting an activity report extend it past this deadline.
        deadline = clock() + ABSOLUTE_SESSION_SECONDS
        db.execute('UPDATE sessions SET expires=MIN(expires,?), absolute_expires=MIN(expires,?) '
                   'WHERE absolute_expires=0', (deadline, deadline))
        db.execute('INSERT OR IGNORE INTO session_settings(id,idle_seconds) VALUES(1,?)', (DEFAULT_IDLE_SECONDS,))
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=list(trusted_hosts))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request,error):
        from starlette.responses import JSONResponse
        # Pydantic defaults may echo an invalid password; never return input values.
        return JSONResponse({'detail':'Solicitud inválida. Revisa los campos y sus longitudes.'},status_code=422)

    def open_store():return store_factory() if store_factory else Store(database_path)

    def peer(request):
        try:return str(ipaddress.ip_address(request.client.host))
        except (ValueError,AttributeError):return 'unknown'

    def prepare_store(request):
        try:
            store = open_store()
        except StoreBusyError:
            request.state.failure_category = 'store_busy'
            raise HTTPException(503, 'Servidor ocupado. Intenta nuevamente.') from None
        def event(event,result='correcto',detail='',account=None):
            store.db.execute('INSERT INTO audit(at,account,device,origin,app,event,result,detail) VALUES(?,?,?,?,?,?,?,?)',
                (now(),account or store.actor or 'sin sesión',store.device,peer(request),'SEFEL API '+VERSION,event,result,str(detail)[:1000 if event == 'cambiar estado de proyecto' else 300]))
        store.event=event
        return store

    @app.middleware('http')
    async def limits(request,call_next):
        if request.headers.get('content-encoding','identity')!='identity':
            from starlette.responses import JSONResponse
            return JSONResponse({'detail':'Codificación no admitida.'},status_code=415)
        # Bound streamed bodies too, even when Content-Length is absent or misleading.
        body=bytearray()
        import_path = re.fullmatch(r'/v1/catalog/import/(recursos|apu|partidas)/(csv|xlsx)/(preview|confirm)', request.url.path)
        attachment_path = re.fullmatch(r'/v1/projects/[1-9][0-9]*/(?:documents|expenses/[1-9][0-9]*/receipts)', request.url.path)
        limit = 10_000_000 if attachment_path and request.method == 'POST' else 1_048_576 if import_path and request.method == 'POST' else BODY_LIMIT
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body)>limit:
                from starlette.responses import JSONResponse
                return JSONResponse({'detail':'Solicitud demasiado grande.'},status_code=413)
        request._body=bytes(body)
        request.state.raw_body = request._body
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        return response

    @app.middleware('http')
    async def correlate_request(request, call_next):
        request_id = secrets.token_hex(16)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            from starlette.responses import JSONResponse
            request.state.failure_category = 'unhandled_exception'
            response = JSONResponse({'detail': 'No se pudo completar la operación.'}, status_code=500)
        response.headers['X-SEFEL-Request-ID'] = request_id
        if response.status_code >= 400:
            route = getattr(request.scope.get('route'), 'path', None) or 'unmatched'
            category = getattr(request.state, 'failure_category',
                               'server_error' if response.status_code >= 500 else 'request_rejected')
            level = logging.ERROR if response.status_code >= 500 else logging.INFO
            logging.getLogger('sefel.request').log(level, json.dumps({
                'time': now(), 'level': logging.getLevelName(level), 'request_id': request_id,
                'route': route, 'operation': getattr(request.state, 'rpc_operation', None),
                'status': response.status_code, 'category': category,
                'duration_ms': round((time.perf_counter() - started) * 1000, 2),
            }))
        return response

    def current_idle_seconds(db):
        row = db.execute('SELECT idle_seconds FROM session_settings WHERE id=1').fetchone()
        return int(row[0]) if row else DEFAULT_IDLE_SECONDS

    def usable_sessions(store, now_ts):
        with state_connection(state_path) as state:
            rows = state.execute(
                'SELECT substr(digest,1,12), account, last_activity, expires, device, auth_epoch, second_factor '
                'FROM sessions WHERE expires>? AND absolute_expires>? '
                'ORDER BY last_activity DESC',
                (now_ts, now_ts),
            ).fetchall()
        accounts = {}
        for session_id, account, activity, expires, device, epoch, factor in rows:
            if account not in accounts:
                try:
                    role = store._role_for_account(account)
                    accounts[account] = (store.worker_epoch(account), role)
                except PermissionError:
                    accounts[account] = None
            identity = accounts[account]
            if identity is None or epoch != identity[0]:
                continue
            if totp_cipher is not None and identity[1] in ADMIN_ROLES and not factor:
                continue
            yield {'session_id': session_id, 'account': account, 'last_activity': activity,
                   'expires': expires, 'device': device}

    def read_active_session(state, request, digest, now_ts):
        blocked = state.execute('SELECT until FROM ip_attempts WHERE ip=?', (peer(request),)).fetchone()
        if blocked and blocked[0] > now_ts:
            raise HTTPException(403, 'La IP de esta conexión está bloqueada.')
        row = state.execute(
            'SELECT account,expires,auth_epoch,second_factor,absolute_expires FROM sessions WHERE digest=?',
            (digest,),
        ).fetchone()
        if not row or row[1] <= now_ts or row[4] <= now_ts:
            raise HTTPException(401, 'La sesión ha vencido. Inicia sesión nuevamente.')
        return row[0], row[2], bool(row[3])

    def session(request):
        auth = request.headers.get('authorization', '')
        if not auth.startswith('Bearer ') or len(auth) > 150:
            raise HTTPException(401, 'Inicia sesión nuevamente.')
        digest = hashlib.sha256(auth[7:].encode()).hexdigest()
        with state_connection(state_path) as state:
            return digest, *read_active_session(state, request, digest, clock())

    def confirm_session(request, digest, identity):
        activity = request.headers.get('x-sefel-user-activity') == '1'
        with state_connection(state_path) as state:
            if activity:
                # Serialize revalidation and renewal with session revocation.
                state.execute('BEGIN IMMEDIATE')
            now_ts = clock()
            if read_active_session(state, request, digest, now_ts) != identity:
                raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
            if activity:
                idle_seconds = current_idle_seconds(state)
                state.execute(
                    'UPDATE sessions SET expires=MIN(absolute_expires,?), last_activity=? WHERE digest=?',
                    (now_ts + idle_seconds, now_ts, digest),
                )

    @app.get('/health')
    def health():return {'service':'SEFEL','version':VERSION}

    @app.post('/v1/register', status_code=202)
    def register(data: WorkerRegistration, request: Request):
        with login_gate:
            cutoff = clock() - 60
            while registrations and registrations[0] <= cutoff:
                registrations.popleft()
            if len(registrations) >= 20:
                raise HTTPException(429, 'Espera un minuto antes de intentar nuevamente.')
            registrations.append(clock())
        with lock:
            store = prepare_store(request)
            try:
                return store.submit_worker(data.rut, data.invitation, data.first_name,
                                           data.last_name, data.email, data.password)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            finally:
                store.close()

    @app.post('/v1/password-reset')
    def reset_password(data: PasswordReset, request: Request):
        ip = peer(request)
        with login_gate:
            current = clock()
            for address in list(login_attempts):
                queue = login_attempts[address]
                while queue and queue[0] <= current - 60: queue.popleft()
                if not queue: del login_attempts[address]
            while global_login_attempts and global_login_attempts[0] <= current - 60: global_login_attempts.popleft()
            queue = login_attempts.setdefault(ip, deque())
            if len(queue) >= 30 or len(global_login_attempts) >= 60:
                raise HTTPException(429, 'Demasiados intentos. Espera un minuto y vuelve a intentar.', headers={'Retry-After':'60'})
            queue.append(current); global_login_attempts.append(current)
        with lock:
            with state_connection(state_path) as state:
                blocked = state.execute('SELECT failures,until FROM ip_attempts WHERE ip=?', (ip,)).fetchone()
                if blocked and blocked[1] > clock():
                    raise HTTPException(429, 'Acceso temporalmente bloqueado. Contacta al administrador.')
            store = prepare_store(request)
            try:
                from password_recovery import redeem_password_reset
                redeem_password_reset(store, data.code, data.new_password, clock=clock)
                return {'reset':True}
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            except Exception:
                request.state.failure_category = 'password_reset_failure'
                raise HTTPException(500, 'No se pudo completar la operación.') from None
            finally:
                store.close()

    @app.post('/v1/login')
    def login(data:Login,request:Request):
        ip=peer(request)
        with login_gate:
            current=clock()
            for address in list(login_attempts):
                queue=login_attempts[address]
                while queue and queue[0]<=current-60:queue.popleft()
                if not queue:del login_attempts[address]
            while global_login_attempts and global_login_attempts[0]<=current-60:
                global_login_attempts.popleft()
            queue=login_attempts.setdefault(ip,deque())
            if len(queue)>=30 or len(global_login_attempts)>=60:
                raise HTTPException(429,'Demasiados intentos. Espera un minuto y vuelve a intentar.',headers={'Retry-After':'60'})
            queue.append(current);global_login_attempts.append(current)
        with lock:
            with state_connection(state_path) as state:
                row=state.execute('SELECT failures,until FROM ip_attempts WHERE ip=?',(ip,)).fetchone()
                if row and row[1]>clock():raise HTTPException(429,'Acceso temporalmente bloqueado. Contacta al administrador.')
            store=prepare_store(request)
            try:
                try:store.login(data.name,data.password)
                except (ValueError,PermissionError):
                    raise HTTPException(401,'Acceso no disponible. Revisa las credenciales o solicita revisar el bloqueo.') from None
                token=secrets.token_urlsafe(32)
                requires_factor = totp_cipher is not None and store.role() in ADMIN_ROLES
                if requires_factor and data.second_factor:
                    with state_connection(state_path) as state:
                        allowed = allow_factor_attempt(state, store.actor, clock())
                    if not allowed:
                        raise HTTPException(429, 'Espera un minuto antes de reintentar el segundo factor.',
                                            headers={'Retry-After': '60'})
                with state_connection(state_path) as state:
                    if requires_factor and not consume_factor(state, totp_cipher, store.actor,
                                                              data.second_factor, clock()):
                        raise HTTPException(401, 'Se requiere un código de autenticación o de recuperación válido.')
                    now_ts = clock()
                    idle_seconds = current_idle_seconds(state)
                    absolute_expires = now_ts + ABSOLUTE_SESSION_SECONDS
                    idle_expires = min(absolute_expires, now_ts + idle_seconds)
                    device = re.sub(r'[^A-Za-z0-9._ -]', '', request.headers.get('x-sefel-device', ''))[:60].strip()
                    state.execute('DELETE FROM sessions WHERE expires<=? OR absolute_expires<=?',(now_ts, now_ts))
                    state.execute('DELETE FROM sessions WHERE digest IN (SELECT digest FROM sessions WHERE account=? ORDER BY expires DESC LIMIT -1 OFFSET 4)',(store.actor,))
                    state.execute('INSERT INTO sessions(digest,account,expires,auth_epoch,second_factor,absolute_expires,last_activity,device) VALUES(?,?,?,?,?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),store.actor,idle_expires,store.worker_epoch(store.actor),int(requires_factor),absolute_expires,now_ts,device))
                return {'token':token,'account':store.actor,'expires_in':idle_seconds,'idle_timeout':idle_seconds,'absolute_expires_in':ABSOLUTE_SESSION_SECONDS}
            finally:store.close()

    @app.post('/v1/logout')
    def logout(request:Request):
        with lock:
            digest,account,_,_=session(request)
            with state_connection(state_path) as state:state.execute('DELETE FROM sessions WHERE digest=?',(digest,))
            return {'closed':True}

    @app.api_route('/v1/catalog/import/{catalog}/{file_format}/{operation}', methods=['GET', 'POST'])
    def catalog_import(catalog: str, file_format: str, operation: str, request: Request, response: Response):
        if catalog not in ('recursos', 'apu', 'partidas') or file_format not in ('csv', 'xlsx'):
            raise HTTPException(404, 'Operación no disponible.')
        if (operation == 'template' and request.method != 'GET') or (operation in ('preview', 'confirm') and request.method != 'POST') or operation not in ('template', 'preview', 'confirm'):
            raise HTTPException(404, 'Operación no disponible.')
        content = request.state.raw_body
        with lock:
            digest, account, auth_epoch, second_factor = session(request)
            store = prepare_store(request)
            store.actor = account
            try:
                if auth_epoch != store.worker_epoch(account):
                    raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
                role = store.role()
                if totp_cipher is not None and role in ADMIN_ROLES and not second_factor:
                    raise HTTPException(401, 'Inicia sesión nuevamente con el segundo factor.')
                confirm_session(request, digest, (account, auth_epoch, second_factor))
                store.guard('catalog')
                revision = str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                response.headers['X-SEFEL-Revision'] = revision
                if operation == 'template':
                    from resource_import import resource_template
                    from catalog_import import catalog_template
                    data = resource_template(file_format) if catalog == 'recursos' else catalog_template(catalog, file_format)
                    response.media_type = 'text/csv; charset=utf-8' if file_format == 'csv' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                    return Response(content=data, media_type=response.media_type, headers={'X-SEFEL-Revision': revision})
                if operation == 'confirm':
                    if request.headers.get('if-match', '') != revision:
                        raise HTTPException(409, 'Los datos cambiaron. Actualiza y revisa el archivo antes de guardar.')
                    expected = request.headers.get('x-sefel-import-sha256', '')
                    if not re.fullmatch(r'[a-f0-9]{64}', expected):
                        raise ValueError('La huella de la vista previa no es válida.')
                    result = store.confirm_resource_import(content, file_format, expected) if catalog == 'recursos' else store.confirm_catalog_import(catalog, content, file_format, expected)
                else:
                    result = store.preview_resource_import(content, file_format) if catalog == 'recursos' else store.preview_catalog_import(catalog, content, file_format)
                response.headers['X-SEFEL-Revision'] = str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                return encode(result)
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from None
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            except sqlite3.IntegrityError:
                raise HTTPException(409, 'Registro duplicado o documento protegido.') from None
            except HTTPException:
                raise
            except Exception:
                request.state.failure_category = 'catalog_import_failure'
                raise HTTPException(500, 'No se pudo completar la operación.') from None
            finally:
                store.close()

    @app.api_route('/v1/projects/{pid}/documents', methods=['GET', 'POST'])
    @app.api_route('/v1/projects/{pid}/documents/{attachment_id}', methods=['GET'])
    @app.api_route('/v1/projects/{pid}/expenses/{expense_id}/receipts', methods=['GET', 'POST'])
    @app.api_route('/v1/projects/{pid}/expenses/{expense_id}/receipts/{attachment_id}', methods=['GET'])
    def project_attachment(pid: int, request: Request, response: Response, expense_id: int | None = None, attachment_id: int | None = None):
        with lock:
            digest, account, auth_epoch, second_factor = session(request)
            store = prepare_store(request)
            store.actor = account
            try:
                if auth_epoch != store.worker_epoch(account):
                    raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
                role = store.role()
                if totp_cipher is not None and role in ADMIN_ROLES and not second_factor:
                    raise HTTPException(401, 'Inicia sesión nuevamente con el segundo factor.')
                confirm_session(request, digest, (account, auth_epoch, second_factor))
                revision = str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                response.headers['X-SEFEL-Revision'] = revision
                if request.method == 'POST':
                    if request.headers.get('if-match', '') != revision:
                        raise HTTPException(409, 'Los datos cambiaron. Actualiza antes de guardar.')
                    from urllib.parse import unquote
                    encoded_name = request.headers.get('x-sefel-filename', '')
                    try:
                        filename = unquote(encoded_name, encoding='utf-8', errors='strict')
                    except UnicodeDecodeError:
                        raise ValueError('Nombre de archivo inválido.') from None
                    content = request.state.raw_body
                    identifier = store.add_project_document(pid, filename, content) if expense_id is None else store.add_expense_receipt(pid, expense_id, filename, content)
                    response.headers['X-SEFEL-Revision'] = str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                    return {'id': identifier}
                if attachment_id is None:
                    return encode(store.project_documents(pid) if expense_id is None else store.expense_receipts(pid, expense_id))
                result = store.project_document(pid, attachment_id) if expense_id is None else store.expense_receipt(pid, expense_id, attachment_id)
                from urllib.parse import quote
                return Response(content=result['content'], media_type=result['media_type'], headers={
                    'Content-Disposition': "attachment; filename*=UTF-8''" + quote(result['file_name'], safe=''),
                    'X-SEFEL-Revision': revision,
                    'X-SEFEL-SHA256': result['sha256'],
                })
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from None
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            except sqlite3.IntegrityError:
                raise HTTPException(409, 'Registro duplicado o documento protegido.') from None
            except HTTPException:
                raise
            except Exception:
                request.state.failure_category = 'attachment_failure'
                raise HTTPException(500, 'No se pudo completar la operación.') from None
            finally:
                store.close()

    @app.post('/v1/call')
    def call(data:Call,request:Request,response:Response):
        with lock:
            digest,account,auth_epoch,second_factor=session(request)
            if data.method not in ALLOWED|EXTRA:raise HTTPException(404,'Operación no disponible.')
            request.state.rpc_operation = data.method
            store=prepare_store(request);store.actor=account
            def budget_revision(bid):
                snapshot = [store.budget(bid), store.lines(bid)]
                data = json.dumps(encode(snapshot), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                return 'budget-' + hashlib.sha256(data.encode('utf-8')).hexdigest()

            def finish(value):
                # The revision belongs to this same locked read/write operation.
                response.headers['X-SEFEL-Revision']=str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                return encode(value)
            try:
                if auth_epoch != store.worker_epoch(account):
                    raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
                role = store.role()
                if totp_cipher is not None and role in ADMIN_ROLES and not second_factor:
                    raise HTTPException(401, 'Inicia sesión nuevamente con el segundo factor.')
                confirm_session(request, digest, (account, auth_epoch, second_factor))
                if data.method == 'load_demo' and not development:
                    raise HTTPException(403, 'La carga DEMO solo está disponible en desarrollo.')
                expected = request.headers.get('if-match', '')
                scoped = data.method in BUDGET_WRITES and expected.startswith('budget-')
                if data.method in ('set_budget_sale_pricing', 'set_budget_component_tax', 'set_budget_component_category', 'issue_classified', 'issue_classified_with_validity'):
                    store.guard_commercial()
                    if not scoped:
                        raise HTTPException(409, 'Recarga la revisión del presupuesto antes de guardar el precio.')
                idempotency = request.headers.get('idempotency-key')
                if idempotency is not None and data.method not in ('add_expense', 'add_commitment'):
                    raise ValueError('La clave de idempotencia no corresponde a esta operación.')
                if idempotency is not None:
                    key_hash = financial_key(idempotency)
                    prior = store.db.execute('SELECT 1 FROM financial_idempotency WHERE account=? AND operation=? AND key_sha256=?', (account, data.method, key_hash)).fetchone()
                else:
                    prior = None
                if data.method in WRITES and not scoped and not prior:
                    current=str(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                    if expected!=current:raise HTTPException(409,'Los datos cambiaron en otra sesión. Actualiza la vista y vuelve a revisar antes de guardar.')
                if data.method in EXTRA:
                    if data.kwargs:raise HTTPException(422,'Argumentos inválidos.')
                    if data.method=='load_demo':
                        store.guard('catalog')
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        from demo_data import populate
                        return finish(populate(store))
                    if data.method=='backup':
                        store.guard('backup')
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        with tempfile.TemporaryDirectory() as directory:
                            destination=Path(directory)/'backup.sqlite3';store.backup(destination)
                            from backup_exports import sanitize_business_backup
                            sanitize_business_backup(destination)
                            if destination.stat().st_size>20_000_000:raise ValueError('Para bases mayores a 20 MB utiliza el respaldo programado del servidor.')
                            return finish(destination.read_bytes())
                    if data.method=='revision':
                        store.guard()
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        return finish(store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision'])
                    if data.method=='session_policy':
                        store.guard()
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        with state_connection(state_path) as state:
                            return finish({'idle_seconds': current_idle_seconds(state), 'min_idle_seconds': MIN_IDLE_SECONDS, 'max_idle_seconds': MAX_IDLE_SECONDS, 'absolute_seconds': ABSOLUTE_SESSION_SECONDS})
                    if data.method=='set_session_policy':
                        if not store.is_installation_owner(account):
                            raise PermissionError('Solo el propietario puede configurar la inactividad de sesiones.')
                        if len(data.args)!=1 or type(data.args[0]) is not int or not (MIN_IDLE_SECONDS <= data.args[0] <= MAX_IDLE_SECONDS):
                            raise ValueError(f'El tiempo de inactividad debe estar entre {MIN_IDLE_SECONDS} y {MAX_IDLE_SECONDS} segundos.')
                        with state_connection(state_path) as state:
                            state.execute('UPDATE session_settings SET idle_seconds=? WHERE id=1', (data.args[0],))
                        with store.db:
                            store.event('configurar inactividad de sesión', detail=f'{data.args[0]}s')
                        return finish({'idle_seconds': data.args[0], 'absolute_seconds': ABSOLUTE_SESSION_SECONDS})
                    store.guard('security')
                    if data.method=='active_sessions':
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        return finish(list(usable_sessions(store, clock())))
                    if data.method=='revoke_session':
                        if len(data.args)!=1 or not isinstance(data.args[0], str) or not re.fullmatch(r'[0-9a-f]{12}', data.args[0]):
                            raise HTTPException(422,'Identificador de sesión inválido.')
                        with state_connection(state_path) as state:
                            target = state.execute('SELECT digest, account FROM sessions WHERE substr(digest,1,12)=?', (data.args[0],)).fetchone()
                            if not target:
                                raise ValueError('Sesión no encontrada.')
                            if target[1] != account and store.is_installation_owner(target[1]) and not store.is_installation_owner(account):
                                raise PermissionError('Solo el propietario puede revocar sesiones propietarias.')
                            state.execute('DELETE FROM sessions WHERE digest=?', (target[0],))
                        with store.db:
                            store.event('revocar sesión remota', detail=target[1])
                        return finish(True)
                    if data.method=='system_metrics':
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        now_ts = clock()
                        audit_rev = store.db.execute('SELECT COALESCE(MAX(id),0) AS revision FROM audit').fetchone()['revision']
                        users_count = store.db.execute('SELECT COUNT(*) AS total FROM users').fetchone()['total']
                        locked_accounts = store.db.execute('SELECT COUNT(*) AS total FROM users WHERE locked_until>?', (time.time(),)).fetchone()['total']
                        pending_workers = store.db.execute("SELECT COUNT(*) AS total FROM worker_enrollment WHERE state='pending'").fetchone()['total']
                        active_sessions = sum(1 for _ in usable_sessions(store, now_ts))
                        with state_connection(state_path) as state:
                            blocked_ips = state.execute('SELECT COUNT(*) FROM ip_attempts WHERE until>?', (now_ts,)).fetchone()[0]
                        engine_name = 'mariadb' if store.__class__.__name__ == 'MariaStore' else 'sqlite'
                        return finish({
                            'service': {'status': 'available', 'version': VERSION, 'engine': engine_name},
                            'database': {
                                'status': 'available',
                                'audit_revision': audit_rev,
                                'users': users_count,
                                'locked_accounts': locked_accounts,
                                'pending_workers': pending_workers,
                            },
                            'sessions': {
                                'status': 'available',
                                'active_sessions': active_sessions,
                                'blocked_ips': blocked_ips,
                            },
                            'backup': backup_metric(os.environ.get('SEFEL_BACKUP_DIR', '').strip()),
                            'host_resources': {
                                'status': 'unavailable',
                                'reason': 'Métricas de infraestructura VPS reservadas al operador A.',
                            },
                        })
                    if data.method=='ip_blocks':
                        if data.args:raise HTTPException(422,'Argumentos inválidos.')
                        with state_connection(state_path) as state:
                            return finish([{'ip':ip,'failures':failures,'until':until} for ip,failures,until in state.execute('SELECT * FROM ip_attempts WHERE until>?',(clock(),))])
                    if len(data.args)!=1:raise HTTPException(422,'Indica una IP.')
                    try:address=str(ipaddress.ip_address(data.args[0]))
                    except (ValueError,TypeError):raise HTTPException(422,'IP inválida.') from None
                    if data.method=='block_ip' and address==peer(request):raise HTTPException(422,'No puedes bloquear la IP de esta sesión.')
                    with state_connection(state_path) as state:
                        if data.method=='unblock_ip':state.execute('DELETE FROM ip_attempts WHERE ip=?',(address,))
                        else:state.execute('INSERT INTO ip_attempts VALUES(?,?,?) ON CONFLICT(ip) DO UPDATE SET failures=excluded.failures,until=excluded.until',(address,3,clock()+LOCKOUT_SECONDS))
                    with store.db:store.event(data.method,detail=address)
                    return finish(True)
                if data.method == 'issue_password_reset':
                    if data.kwargs or len(data.args) != 1 or type(data.args[0]) is not int:
                        raise HTTPException(422, 'Argumentos inválidos.')
                    from password_recovery import issue_password_reset
                    return finish(issue_password_reset(store, data.args[0], clock=clock))
                if data.method == 'client_capabilities':
                    if data.args or data.kwargs:
                        raise HTTPException(422, 'Argumentos inválidos.')
                    store.guard()
                    store.db.execute('SELECT account,operation,key_sha256,request_sha256,project_id,result_id FROM financial_idempotency WHERE 1=0').fetchall()
                    return finish(['financial-idempotency-v1', 'budget-sale-pricing-v1',
                                   'budget-tax-components-v1', 'budget-sale-pricing-tax-basis-v1', 'quote-validity-explicit-v1',
                                   'project-budget-items-v1', 'sodimac-manual-v1', 'sodimac-public-catalog-v1', 'sodimac-public-catalog-v2'])
                if data.method == 'has_installation_owner':
                    store.guard('security')
                method = (store.set_classified_sale_pricing if data.method == 'set_budget_sale_pricing'
                          else getattr(store, data.method))
                try:
                    args=decode(data.args);kwargs=decode(data.kwargs)
                    arguments=inspect.signature(method).bind(*args,**kwargs).arguments
                    for name,value in arguments.items():
                        if name=='content' and data.method=='document_bytes':continue
                        if name=='values' and data.method=='set_allocations':
                            if not isinstance(value,dict) or any(isinstance(v,(dict,list,bytes)) for v in value.values()):raise ValueError()
                        elif isinstance(value,(dict,list,bytes)):raise ValueError()
                except (ValueError,TypeError):raise HTTPException(422,'Argumentos inválidos.') from None
                if scoped:
                    bid = arguments.get('bid')
                    if type(bid) is not int or not 1 <= bid < 2**63 or expected != budget_revision(bid):
                        raise HTTPException(409, 'El presupuesto cambió. Recarga los datos antes de guardar.')
                    store._expected_budget_revision = expected
                if data.method in ('budget', 'lines', 'total', 'budget_sale_pricing', 'budget_tax_components'):
                    # Bind data and revision to one database snapshot, including across processes.
                    from business_rules import decimal_sum
                    @contextmanager
                    def consistent_budget_read():
                        if hasattr(store.db, 'read_snapshot'):
                            with store.db.read_snapshot():
                                yield
                        else:
                            store.db.execute('BEGIN')
                            try:
                                yield
                            finally:
                                store.db.rollback()
                    with consistent_budget_read():
                        header = store.budget(arguments['bid'])
                        lines = store.lines(arguments['bid'])
                        snapshot = [header, lines]
                        payload = json.dumps(encode(snapshot), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                        response.headers['X-SEFEL-Budget-Revision'] = 'budget-' + hashlib.sha256(payload.encode('utf-8')).hexdigest()
                        if data.method == 'budget_sale_pricing' and header['status'] == 'En elaboración':
                            try:
                                result = store.budget_classified_sale_pricing(arguments['bid'])
                            except ValueError:
                                result = None
                        elif data.method in ('budget_sale_pricing', 'budget_tax_components'):
                            result = method(*args, **kwargs)
                        elif data.method == 'total':
                            result = decimal_sum(row['subtotal'] for row in lines)
                        else:
                            result = header if data.method == 'budget' else lines
                    return finish(result)
                # Generate the canonical customer PDF at the trusted server.
                if data.method=='document_bytes':
                    bound=inspect.signature(method).bind(*args,**kwargs)
                    if bound.arguments.get('content') is not None:raise HTTPException(403,'El PDF se genera únicamente en el servidor.')
                    bid=bound.arguments['bid'];result=store.document_bytes(bid)
                    if result is None:
                        from documents import build_pdf
                        result=store.document_bytes(bid,build_pdf(store.customer_document(bid)))
                else:
                    store.automatic_creation_codes = automatic_codes
                    if idempotency is not None:
                        method = getattr(store, data.method + '_once')
                        result = method(idempotency, *args, **kwargs)
                    else:
                        # Legacy clients use 'issue'; both entry points enforce tax classification.
                        target = store.issue_classified if data.method == 'issue' else method
                        result=target(*args,**kwargs)
                if data.method == 'review_worker' and result['account'] and arguments.get('action') in ('disable','role','revoke_sessions'):
                    with state_connection(state_path) as state:
                        state.execute('DELETE FROM sessions WHERE account=?', (result['account'],))
                return finish(result)
            except PermissionError as exc:raise HTTPException(403,str(exc)) from None
            except BudgetRevisionConflict:raise HTTPException(409, 'El presupuesto cambió. Recarga los datos antes de guardar.') from None
            except FinancialKeyConflict as exc:raise HTTPException(409,str(exc)) from None
            except FinancialConfirmationError:
                request.state.failure_category = 'financial_confirmation_integrity'
                raise HTTPException(500, 'No se pudo verificar la operación financiera.') from None
            except ValueError as exc:raise HTTPException(422,str(exc)) from None
            except sqlite3.IntegrityError:raise HTTPException(409,'Registro duplicado o documento protegido.') from None
            except HTTPException:raise
            except Exception:
                request.state.failure_category = 'rpc_failure'
                raise HTTPException(500,'No se pudo completar la operación.') from None
            finally:store.close()

    catalog_refresh_gate = threading.Lock()
    catalog_cache = state_path.parent / 'sodimac-catalog.json'
    catalog_status = {'state': 'idle'}

    @app.api_route('/v1/sodimac/catalog', methods=['GET', 'POST'])
    def sodimac_catalog(request: Request):
        from sodimac_catalog_refresh import refresh
        with lock:
            digest, account, auth_epoch, second_factor = session(request)
            store = prepare_store(request)
            store.actor = account
            try:
                if auth_epoch != store.worker_epoch(account):
                    raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
                role = store.role()
                if totp_cipher is not None and role in ADMIN_ROLES and not second_factor:
                    raise HTTPException(401, 'Inicia sesión nuevamente con el segundo factor.')
                confirm_session(request, digest, (account, auth_epoch, second_factor))
                store.guard('catalog' if request.method == 'POST' else 'business')
                if role == 'Jefe de Terreno':
                    raise PermissionError('Tu perfil no tiene acceso a información comercial.')
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from None
            finally:
                store.close()
        if request.method == 'POST':
            if not catalog_refresh_gate.acquire(blocking=False):
                raise HTTPException(409, 'Ya hay una actualización en curso.')
            catalog_status['state'] = 'updating'
            def run_refresh():
                try:
                    refresh(catalog_cache)
                    catalog_status['state'] = 'complete'
                except Exception:
                    catalog_status['state'] = 'failed'
                finally:
                    catalog_refresh_gate.release()
            try:
                threading.Thread(target=run_refresh, name='sefel-sodimac-refresh', daemon=True).start()
            except Exception:
                catalog_status['state'] = 'failed'
                catalog_refresh_gate.release()
                raise HTTPException(503, 'No se pudo iniciar la actualización.') from None
            return {'status': 'updating'}
        if not catalog_cache.is_file():
            return {'observed_at': None, 'categories': [], 'coverage': 'sin_actualizar', 'products': [], 'status': catalog_status['state']}
        try:
            if catalog_cache.stat().st_size > 8_000_000:
                raise ValueError('Catálogo demasiado grande.')
            data = json.loads(catalog_cache.read_text(encoding='utf-8'))
            data['status'] = catalog_status['state']
            return data
        except (ValueError, OSError):
            raise HTTPException(503, 'No se pudo leer el catálogo guardado.') from None

    catalog_index = state_path.parent / 'sodimac-index.sqlite'
    index_stop = threading.Event()
    index_status = {'state': 'idle'}

    @app.api_route('/v1/sodimac/catalog-v2', methods=['GET', 'POST', 'DELETE'])
    def sodimac_catalog_v2(request: Request):
        from sodimac_catalog_index import CATEGORIES, search, start_new_cycle, update_batch
        with lock:
            digest, account, auth_epoch, second_factor = session(request)
            store = prepare_store(request)
            store.actor = account
            try:
                if auth_epoch != store.worker_epoch(account):
                    raise HTTPException(401, 'La sesión requiere iniciar nuevamente.')
                role = store.role()
                if totp_cipher is not None and role in ADMIN_ROLES and not second_factor:
                    raise HTTPException(401, 'Inicia sesión nuevamente con el segundo factor.')
                confirm_session(request, digest, (account, auth_epoch, second_factor))
                store.guard('business' if request.method == 'GET' else 'catalog')
                if role == 'Jefe de Terreno':
                    raise PermissionError('Tu perfil no tiene acceso a información comercial.')
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from None
            finally:
                store.close()
        if request.method == 'GET':
            try:
                query = request.query_params.get('q', '')
                offset = int(request.query_params.get('offset', '0'))
                result = search(catalog_index, query=query, offset=offset)
            except (ValueError, TypeError):
                raise HTTPException(422, 'Búsqueda inválida.') from None
            except (OSError, sqlite3.Error):
                raise HTTPException(503, 'No se pudo leer el catálogo guardado.') from None
            result['status'] = index_status['state']
            return result
        if request.method == 'DELETE':
            index_stop.set()
            return {'status': 'stopping' if index_status['state'] == 'updating' else index_status['state']}
        if not catalog_refresh_gate.acquire(blocking=False):
            raise HTTPException(409, 'Ya hay una actualización en curso.')
        index_stop.clear()
        index_status['state'] = 'updating'
        def run_index():
            try:
                progress = search(catalog_index, limit=1)['progress']
                if len(progress) == len(CATEGORIES) and all(p['total_pages'] and p['next_page'] > p['total_pages'] for p in progress):
                    start_new_cycle(catalog_index)
                while not index_stop.is_set():
                    result = update_batch(catalog_index, stop=index_stop)
                    if result['finished']:
                        index_status['state'] = 'complete'
                        return
                index_status['state'] = 'stopped'
            except Exception:
                index_status['state'] = 'failed'
            finally:
                catalog_refresh_gate.release()
        try:
            threading.Thread(target=run_index, name='sefel-sodimac-index', daemon=True).start()
        except Exception:
            index_status['state'] = 'failed'
            catalog_refresh_gate.release()
            raise HTTPException(503, 'No se pudo iniciar la actualización.') from None
        return {'status': 'updating'}

    return app


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--state',type=Path,required=True);parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--public-host',required=True)
    parser.add_argument('--maria-config',type=Path,help='Archivo privado con credencial restringida a la base SEFEL.')
    parser.add_argument('--automatic-codes', action='store_true',
                        help='Requiere códigos automáticos en las altas por RPC.')
    parser.add_argument('--admin-totp-key', type=Path,
                        help='Archivo privado de la clave de cifrado del segundo factor administrativo.')
    parser.add_argument('--log-max-bytes', type=int, default=2_000_000,
                        help='Tamaño máximo del registro técnico antes de rotarlo.')
    parser.add_argument('--log-backup-count', type=int, default=3,
                        help='Número de archivos técnicos rotados que se conservan.')
    args=parser.parse_args()
    if args.log_max_bytes < 1 or args.log_backup_count < 1:
        parser.error('El tamaño y la cantidad de archivos rotados deben ser positivos.')
    cipher = None
    if args.admin_totp_key:
        from cryptography.fernet import Fernet
        cipher = Fernet(args.admin_totp_key.read_bytes().strip())
    factory=None
    if args.maria_config:
        from maria_store import MariaStore
        config=json.loads(args.maria_config.read_text(encoding='utf-8-sig'))
        factory=lambda:MariaStore(config,args.data)
        checked=factory()
        try:
            checked.has_installation_owner()
            checked.worker_epoch('')
            checked.db.execute('SELECT project_id, account FROM project_assignments LIMIT 0')
            checked.db.execute('SELECT project_id, budget_id FROM project_budget_links LIMIT 0')
            checked.db.execute('SELECT project_name, project_client, project_client_id FROM projects LIMIT 0')
        except Exception:
            raise SystemExit('MariaDB requiere las migraciones de identidad, asignaciones y proyectos (016 y 017) antes de iniciar.') from None
        else:
            try:
                checked.db.execute('SELECT sale_gross_override, sale_overhead, sale_pricing_snapshot FROM budgets LIMIT 0')
            except Exception:
                raise SystemExit('MariaDB requiere la migración de precio de venta (018) antes de iniciar.') from None
            try:
                checked.db.execute('SELECT tax_treatment, cost_category FROM resources LIMIT 0')
            except Exception:
                raise SystemExit('MariaDB requiere la migración de preferencias de recursos (019) antes de iniciar.') from None
        finally:
            checked.close()
    elif not args.data.is_file():raise SystemExit('Importa y verifica primero la base. No se crea una base vacía por red.')
    import uvicorn
    args.state.parent.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler(
        args.state.parent / 'server.log', maxBytes=args.log_max_bytes,
        backupCount=args.log_backup_count, encoding='utf-8',
    )])
    uvicorn.run(create_app(args.data,args.state,store_factory=factory,trusted_hosts=(args.public_host,'127.0.0.1','localhost'),
                           automatic_codes=args.automatic_codes,totp_cipher=cipher),
                host='127.0.0.1',port=args.port,proxy_headers=True,forwarded_allow_ips='127.0.0.1',access_log=False,limit_concurrency=20,log_config=None)


if __name__=='__main__':main()
