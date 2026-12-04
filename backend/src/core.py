"""SEFEL 1.0: dominio y persistencia local; sin dependencias externas."""
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import sqlite3
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

VERSION = '1.8.0-rc5'
CATEGORIES = ('Material', 'Mano de obra', 'Equipo', 'Herramienta')
ITERATIONS = 600_000
LOCKOUT_SECONDS = 8 * 60 * 60
ROLES = ('Administrador','Cargo Mayor','Jefe de Terreno')
PROJECT_STATES=('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def amount(value, positive=False, *, scale=4):
    text = str(value).strip().replace(',', '.')
    if not re.fullmatch(rf'\d{{1,12}}(?:\.\d{{1,{scale}}})?', text):
        raise ValueError(f'Usa un número sin separadores de miles y con hasta {scale} decimales.')
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ValueError('Número inválido.') from None
    if number > Decimal('1000000000') or (positive and number <= 0):
        raise ValueError('El valor debe ser positivo y no superar 1.000.000.000.')
    return number


def rounded(value):
    return MONEY.round(value)


def money(value):
    return MONEY.format(value)


def required(value, label, limit=180):
    if not isinstance(value,str):
        raise ValueError(f'{label}: ingresa texto válido.')
    value = value.strip()
    if not value or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f'{label}: obligatorio, máximo {limit} caracteres y sin controles.')
    return value


from academic_features import AcademicFeatures
from business_rules import MONEY, decimal_product, decimal_sum, decimal_text, rut, iso_date


from workers import SCHEMA as WORKER_SCHEMA, Workers


class Store(AcademicFeatures, Workers):
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.migrate()
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS company(
          id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL,
          tax_id TEXT NOT NULL DEFAULT '',email TEXT NOT NULL DEFAULT '',
          phone TEXT NOT NULL DEFAULT '',address TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS users(
          name TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL,
          iterations INTEGER NOT NULL, failures INTEGER NOT NULL DEFAULT 0,
          locked_until REAL NOT NULL DEFAULT 0, role TEXT NOT NULL DEFAULT 'Cargo Mayor' CHECK(role IN ('Administrador','Cargo Mayor','Jefe de Terreno')));
        CREATE TABLE IF NOT EXISTS resources(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
          unit TEXT NOT NULL, price TEXT NOT NULL CHECK(CAST(price AS REAL)>=0),
          active INTEGER NOT NULL CHECK(active IN (0,1)),
          supplier_id INTEGER REFERENCES contacts(id));
        CREATE TABLE IF NOT EXISTS items(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          description TEXT NOT NULL, unit TEXT NOT NULL,
          active INTEGER NOT NULL CHECK(active IN (0,1)));
        CREATE TABLE IF NOT EXISTS apus(
          id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL UNIQUE REFERENCES items(id));
        CREATE TABLE IF NOT EXISTS components(
          apu_id INTEGER NOT NULL REFERENCES apus(id),
          resource_id INTEGER NOT NULL REFERENCES resources(id),
          consumption TEXT NOT NULL CHECK(CAST(consumption AS REAL)>0),
          PRIMARY KEY(apu_id,resource_id));
        CREATE TABLE IF NOT EXISTS budgets(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, date TEXT NOT NULL,
          project TEXT NOT NULL, client TEXT NOT NULL,
          status TEXT NOT NULL CHECK(status IN ('En elaboración','Emitido')),
          issued_at TEXT, client_id INTEGER REFERENCES contacts(id),
          client_snapshot TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS budget_lines(
          id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL REFERENCES budgets(id),
          item_id INTEGER NOT NULL REFERENCES items(id), code TEXT NOT NULL,
          name TEXT NOT NULL, unit TEXT NOT NULL, quantity TEXT NOT NULL,
          unit_price TEXT NOT NULL, breakdown TEXT NOT NULL,
          UNIQUE(budget_id,item_id));
        CREATE INDEX IF NOT EXISTS resource_category ON resources(category,active);
        CREATE INDEX IF NOT EXISTS budget_state_date ON budgets(status,date);
        CREATE INDEX IF NOT EXISTS component_resource ON components(resource_id);
        CREATE TABLE IF NOT EXISTS audit(
          id INTEGER PRIMARY KEY, at TEXT NOT NULL, account TEXT NOT NULL,
          device TEXT NOT NULL, origin TEXT NOT NULL, app TEXT NOT NULL,
          event TEXT NOT NULL, result TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS immutable_budget BEFORE UPDATE ON budgets
          WHEN OLD.status='Emitido' BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
        CREATE TRIGGER IF NOT EXISTS keep_budget BEFORE DELETE ON budgets
          WHEN OLD.status='Emitido' BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
        CREATE TRIGGER IF NOT EXISTS immutable_lines_update BEFORE UPDATE ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido'
            OR (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
        CREATE TRIGGER IF NOT EXISTS immutable_lines_delete BEFORE DELETE ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
        CREATE TRIGGER IF NOT EXISTS immutable_lines_insert BEFORE INSERT ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
        ''')
        self.actor = None
        self.device = socket.gethostname()
        self.dummy_salt = secrets.token_bytes(16)
        try:
            self.migrate_academic()
            self.db.executescript(WORKER_SCHEMA)
            self.db.execute("""CREATE TABLE IF NOT EXISTS project_assignments (
                project_id INTEGER NOT NULL REFERENCES projects(id),
                account TEXT NOT NULL REFERENCES users(name),
                PRIMARY KEY (project_id, account)
            )""")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS supplier_price_offers (
                    id INTEGER PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id),
                    supplier_id INTEGER NOT NULL REFERENCES contacts(id),
                    supplier_name TEXT NOT NULL,
                    sku TEXT NOT NULL,
                    source TEXT NOT NULL,
                    observed_on TEXT NOT NULL,
                    package_quantity TEXT NOT NULL CHECK(CAST(package_quantity AS REAL)>0),
                    package_unit TEXT NOT NULL,
                    published_price TEXT NOT NULL CHECK(CAST(published_price AS REAL)>0),
                    currency TEXT NOT NULL CHECK(length(currency)=3),
                    price_basis TEXT NOT NULL CHECK(price_basis IN ('neto','total','sin_confirmar')),
                    terms TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    recorded_by TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS supplier_offer_history ON supplier_price_offers(resource_id, observed_on, id);
                CREATE TABLE IF NOT EXISTS resource_price_changes (
                    id INTEGER PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id),
                    offer_id INTEGER REFERENCES supplier_price_offers(id),
                    old_price TEXT NOT NULL CHECK(CAST(old_price AS REAL)>=0),
                    new_price TEXT NOT NULL CHECK(CAST(new_price AS REAL)>=0),
                    old_unit TEXT NOT NULL,
                    new_unit TEXT NOT NULL,
                    previous_supplier_id INTEGER REFERENCES contacts(id),
                    supplier_id INTEGER REFERENCES contacts(id),
                    supplier_name TEXT NOT NULL,
                    source TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    changed_by TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS resource_price_history ON resource_price_changes(resource_id, id);
            """)
            for table in ('supplier_price_offers', 'resource_price_changes'):
                for action in ('UPDATE', 'DELETE'):
                    self.db.execute(f'CREATE TRIGGER IF NOT EXISTS keep_{table}_{action.lower()} '
                                    f'BEFORE {action} ON {table} '
                                    "BEGIN SELECT RAISE(ABORT,'Historial de precios inmutable'); END")
            self.db.execute("""CREATE TABLE IF NOT EXISTS price_reference_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resource_id INTEGER NOT NULL REFERENCES resources(id),
                source TEXT NOT NULL,
                product_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                url TEXT NOT NULL,
                package_quantity TEXT NOT NULL,
                package_unit TEXT NOT NULL,
                target_unit TEXT NOT NULL,
                price_clp INTEGER NOT NULL,
                normalized_unit_price TEXT NOT NULL,
                observed_at TEXT NOT NULL
            )""")
        except Exception:
            self.db.close()
            raise

    def migrate(self):
        """Expansión aditiva; copia previa y transacción sin modificar emitidos."""
        version=self.db.execute('PRAGMA user_version').fetchone()[0]
        if version>6:
            raise ValueError('La base pertenece a una versión más reciente de SEFEL.')
        existing=self.db.execute("SELECT 1 FROM sqlite_master WHERE name='budgets'").fetchone()
        if version<6 and existing:
            destination=self.path.with_name(self.path.stem+'-antes-v6-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
            backup=sqlite3.connect(destination)
            try:self.db.backup(backup)
            finally:backup.close()
        if version<4:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                self.db.execute('''CREATE TABLE IF NOT EXISTS contacts(
                  id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('Cliente','Proveedor')),
                  code TEXT NOT NULL, name TEXT NOT NULL, tax_id TEXT NOT NULL DEFAULT '',
                  email TEXT NOT NULL DEFAULT '',phone TEXT NOT NULL DEFAULT '',address TEXT NOT NULL DEFAULT '',
                  active INTEGER NOT NULL CHECK(active IN (0,1)),UNIQUE(kind,code))''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS projects(
                  id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
                  state TEXT NOT NULL CHECK(state IN ('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')),
                  updated_at TEXT NOT NULL)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS customer_documents(
                  budget_id INTEGER PRIMARY KEY REFERENCES budgets(id), content BLOB NOT NULL,
                  sha256 TEXT NOT NULL, created_at TEXT NOT NULL)''')
                self.db.execute('''CREATE TRIGGER IF NOT EXISTS keep_customer_pdf_update BEFORE UPDATE ON customer_documents
                  BEGIN SELECT RAISE(ABORT,'Documento emitido inmutable'); END''')
                self.db.execute('''CREATE TRIGGER IF NOT EXISTS keep_customer_pdf_delete BEFORE DELETE ON customer_documents
                  BEGIN SELECT RAISE(ABORT,'Documento emitido inmutable'); END''')
                if existing:
                    columns={r[1] for r in self.db.execute('PRAGMA table_info(budgets)')}
                    if 'client_id' not in columns:self.db.execute('ALTER TABLE budgets ADD COLUMN client_id INTEGER REFERENCES contacts(id)')
                    if 'client_snapshot' not in columns:self.db.execute("ALTER TABLE budgets ADD COLUMN client_snapshot TEXT NOT NULL DEFAULT '{}'")
                    columns={r[1] for r in self.db.execute('PRAGMA table_info(resources)')}
                    if 'supplier_id' not in columns:self.db.execute('ALTER TABLE resources ADD COLUMN supplier_id INTEGER REFERENCES contacts(id)')
                if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
                    columns={r[1] for r in self.db.execute('PRAGMA table_info(users)')}
                    if 'role' not in columns:
                        self.db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'Cargo Mayor' CHECK(role IN ('Administrador','Cargo Mayor','Jefe de Terreno'))")
                        self.db.execute("UPDATE users SET role='Administrador' WHERE name='admin'")
                self.db.execute('PRAGMA user_version=4')
        if version<5:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                self.db.execute('''CREATE TABLE project_allocations(
                  project_id INTEGER NOT NULL REFERENCES projects(id),
                  category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
                  amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>=0),
                  PRIMARY KEY(project_id,category))''')
                self.db.execute('''CREATE TABLE project_expenses(
                  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
                  category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
                  date TEXT NOT NULL, description TEXT NOT NULL, reference TEXT NOT NULL,
                  amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>0),
                  account TEXT NOT NULL, created_at TEXT NOT NULL,
                  void_reason TEXT, voided_at TEXT)''')
                self.db.execute('CREATE INDEX expense_project ON project_expenses(project_id)')
                self.db.execute('PRAGMA user_version=5')

    def contacts(self,kind,search=''):
        self.guard()
        return self.rows('''SELECT * FROM contacts WHERE kind=? AND
          (instr(lower(name),lower(?))>0 OR instr(lower(code),lower(?))>0 OR instr(tax_id,?)>0) ORDER BY name''',
          (kind,search,search,search))

    def company(self):
        self.guard()
        row=self.db.execute('SELECT * FROM company WHERE id=1').fetchone()
        return dict(row) if row else {'name':'SEFEL Ingeniería & Construcción','tax_id':'','email':'','phone':'','address':''}

    def save_company(self,name,tax_id='',email='',phone='',address=''):
        self.guard('company')
        name=required(name,'Nombre de la empresa')
        tax_id=rut(tax_id)
        for text in (tax_id,email,phone,address):
            if not isinstance(text,str) or len(text)>250 or any(ord(c)<32 for c in text):raise ValueError('Datos de empresa inválidos.')
        if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Correo electrónico inválido.')
        with self.db:
            self.db.execute('INSERT INTO company VALUES(1,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,tax_id=excluded.tax_id,email=excluded.email,phone=excluded.phone,address=excluded.address',
                (name,tax_id.strip(),email.strip(),phone.strip(),address.strip()))
            self.event('actualizar datos de empresa')

    def save_contact(self,kind,code,name,tax_id='',email='',phone='',address='',active=True,cid=None):
        self.guard('catalog')
        if kind not in ('Cliente','Proveedor'):raise ValueError('Tipo de contacto inválido.')
        name=required(name,'Nombre / razón social')
        tax_id=rut(tax_id)
        for value,limit in [(tax_id,25),(email,180),(phone,40),(address,250)]:
            if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 for c in value):raise ValueError('Datos de contacto inválidos o demasiado extensos.')
        if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Correo electrónico inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if cid is not None and not self.db.execute(
                'SELECT 1 FROM contacts WHERE id=? AND kind=?', (cid, kind)
            ).fetchone():
                raise ValueError('El contacto no existe para el tipo indicado.')
            code=self.validated_code(code,'contacts','CLI' if kind=='Cliente' else 'PRO',cid,kind)
            values=(code,name,tax_id.strip(),email.strip(),phone.strip(),address.strip(),int(active))
            if cid is None:
                cid=self.db.execute('INSERT INTO contacts(code,name,tax_id,email,phone,address,active,kind) VALUES(?,?,?,?,?,?,?,?)',(*values,kind)).lastrowid
            else:
                self.db.execute('UPDATE contacts SET code=?,name=?,tax_id=?,email=?,phone=?,address=?,active=? WHERE id=? AND kind=?',(*values,cid,kind))
            self.event('guardar '+kind.lower(),detail=cid)
        return cid

    def set_supplier(self,rid,cid):
        self.guard('catalog')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if not self.db.execute('SELECT 1 FROM resources WHERE id=?', (rid,)).fetchone():
                raise ValueError('El recurso no existe.')
            if cid is not None:
                contact=self.db.execute("SELECT 1 FROM contacts WHERE id=? AND kind='Proveedor' AND active=1",(cid,)).fetchone()
                if not contact:raise ValueError('Selecciona un proveedor activo.')
            self.db.execute('UPDATE resources SET supplier_id=? WHERE id=?',(cid,rid))
            self.event('asociar proveedor',detail=rid)

    def rows(self, query, args=()):
        self.guard()
        return [dict(row) for row in self.db.execute(query, args)]

    def event(self, event, result='correcto', detail='', account=None):
        self.db.execute('INSERT INTO audit(at,account,device,origin,app,event,result,detail) VALUES(?,?,?,?,?,?,?,?)',
                        (now(), account or self.actor or 'sin sesión', self.device,
                         'local (sin conexión entrante)', 'SEFEL Desktop '+VERSION,
                         event, result, str(detail)[:300]))

    def role(self):
        if not self.actor:raise PermissionError('Inicia sesión para realizar esta operación.')
        user=self.db.execute('SELECT role,locked_until FROM users WHERE name=?',(self.actor,)).fetchone()
        if not user or self.worker_is_disabled(self.actor):raise PermissionError('La cuenta de la sesión no existe.')
        if user['locked_until']>time.time():raise PermissionError('Esta cuenta está bloqueada. Vuelve a iniciar sesión cuando sea habilitada.')
        return 'Administrador principal' if self.is_installation_owner(self.actor) else user['role']

    def allowed(self,permission='business'):
        try:role=self.role()
        except PermissionError:return False
        permissions={'Administrador principal':{'security','business','catalog','backup','company'},
          'Administrador':{'security'},
          'Cargo Mayor':{'business','catalog','backup','company'},
          'Jefe de Terreno':{'business'}}
        return permission in permissions.get(role,set())

    def guard(self,permission='business'):
        if not self.allowed(permission):raise PermissionError('Tu perfil no tiene permiso para esta operación.')

    def security_events(self):
        self.guard('security')
        return [dict(r) for r in self.db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 200')]

    def accounts(self):
        self.guard('security')
        return [dict(r) for r in self.db.execute(
            "SELECT u.name,CASE WHEN o.account IS NOT NULL THEN 'Administrador principal' ELSE u.role END AS role,"
            "u.failures,u.locked_until FROM users u LEFT JOIN installation_owner o ON o.account=u.name ORDER BY u.name"
        )]

    def create_account(self,name,password,role):
        self.guard('security')
        if self.has_installation_owner():
            raise PermissionError('Usa RUT autorizados y aprobación para incorporar trabajadores.')
        name=required(name,'Usuario',60).casefold()
        if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{2,59}',name):
            raise ValueError('Usuario: entre 3 y 60 letras minúsculas, números, punto, guion o guion bajo.')
        if role not in ROLES:raise ValueError('Perfil inválido.')
        if not 12<=len(password)<=128:raise ValueError('La contraseña debe tener entre 12 y 128 caracteres.')
        salt=secrets.token_bytes(16)
        digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,ITERATIONS)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.guard('security')
            self.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',(name,salt,digest,ITERATIONS,role))
            self.event('crear cuenta',detail=name+' / '+role)

    def block_account(self,name):
        self.guard('security')
        if name==self.actor or self.is_installation_owner(name):raise ValueError('La cuenta propia o propietaria está protegida.')
        if self.has_installation_owner() and not self.is_installation_owner(self.actor):
            target = self.db.execute('SELECT role FROM users WHERE name=?', (name,)).fetchone()
            if target and target['role']=='Administrador':
                raise PermissionError('Solo el propietario puede bloquear un perfil técnico.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.guard('security')
            if not self.db.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone():raise ValueError('Cuenta no encontrada.')
            self.db.execute('UPDATE users SET locked_until=? WHERE name=?',(time.time()+LOCKOUT_SECONDS,name))
            self.event('bloquear cuenta 8 horas',detail=name)

    def unblock_account(self,name):
        self.guard('security')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.guard('security')
            if not self.db.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone():raise ValueError('Cuenta no encontrada.')
            self.db.execute('UPDATE users SET failures=0,locked_until=0 WHERE name=?',(name,))
            self.event('desbloquear cuenta',detail=name)

    def has_users(self):
        return bool(self.db.execute('SELECT 1 FROM users LIMIT 1').fetchone())

    def create_admin(self, name, password):
        name = required(name, 'Usuario', 60).casefold()
        if not 12 <= len(password) <= 128:
            raise ValueError('La contraseña debe tener entre 12 y 128 caracteres.')
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITERATIONS)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.has_users():
                raise ValueError('La cuenta inicial ya existe.')
            self.db.execute('INSERT INTO users(name,salt,digest,iterations) VALUES(?,?,?,?)',
                            (name, salt, digest, ITERATIONS))
            self.event('crear cuenta inicial', account=name)

    def login(self, name, password):
        name = required(name, 'Usuario', 60).casefold()
        if len(password) > 128:
            raise ValueError('Credenciales no válidas.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            account = self.worker_login_account(name)
            user = self.db.execute('SELECT * FROM users WHERE name=?', (account,)).fetchone()
            name = account if user else 'sin identificar'
            digest = hashlib.pbkdf2_hmac('sha256', password.encode(),
                                         user['salt'] if user else self.dummy_salt,
                                         user['iterations'] if user else ITERATIONS)
            blocked = user and (user['locked_until'] > time.time() or self.worker_is_disabled(name))
            valid = user is not None and hmac.compare_digest(digest, user['digest'])
            if blocked or not valid:
                if user and not blocked:
                    failures = user['failures'] + 1 if user['locked_until']==0 else 1
                    self.db.execute('UPDATE users SET failures=?,locked_until=? WHERE name=?',
                                    (failures, time.time()+LOCKOUT_SECONDS if failures>=3 else 0, name))
                self.event('inicio de sesión','bloqueado' if blocked else 'rechazado',account=name)
            else:
                self.db.execute('UPDATE users SET failures=0,locked_until=0 WHERE name=?',(name,))
                self.event('inicio de sesión',account=name)
        if blocked or not valid:
            raise ValueError('Acceso no disponible. Revisa las credenciales o solicita al administrador revisar el bloqueo.')
        self.actor = name

    def logout(self):
        with self.db:
            self.event('cierre de sesión')
        self.actor = None

    def resources(self, search='', category='Todas'):
        self.guard()
        return self.rows('''SELECT * FROM resources WHERE
          (instr(lower(code),lower(?))>0 OR instr(lower(name),lower(?))>0)
          AND (?='Todas' OR category=?) ORDER BY code''', (search,search,category,category))

    def price_references(self, resource_id):
        self.guard('business')
        if type(resource_id) is not int or resource_id <= 0:
            raise ValueError('Recurso inválido.')
        return self.rows(
            'SELECT * FROM price_reference_history WHERE resource_id=? ORDER BY observed_at DESC, id DESC',
            (resource_id,),
        )

    def record_price_reference(self, resource_id, source, product_id, sku_id, url,
                               package_quantity, package_unit, price_clp):
        from sodimac_reference import normalize_unit_price, validate_url
        self.guard('catalog')
        if type(resource_id) is not int or resource_id <= 0:
            raise ValueError('Recurso inválido.')
        source = required(source, 'Fuente', 60)
        product_id = required(product_id, 'Producto', 60)
        sku_id = required(sku_id, 'SKU', 60)
        validate_url(url)
        if type(price_clp) is not int or not (0 < price_clp <= 1_000_000_000):
            raise ValueError('Precio referencial inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.guard('catalog')
            resource = self.db.execute('SELECT id, unit FROM resources WHERE id=?', (resource_id,)).fetchone()
            if not resource:
                raise ValueError('Recurso no encontrado.')
            normalized = normalize_unit_price(price_clp, package_quantity, package_unit, resource['unit'])
            observed_at = now()
            rid = self.db.execute(
                'INSERT INTO price_reference_history(resource_id,source,product_id,sku_id,url,'
                'package_quantity,package_unit,target_unit,price_clp,normalized_unit_price,observed_at) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (resource_id, source, product_id, sku_id, url, str(package_quantity),
                 str(package_unit), resource['unit'], price_clp, str(normalized), observed_at),
            ).lastrowid
            self.event('registrar referencia de precio', detail=f'{resource_id}: {sku_id}: {normalized}')
        return {'id': rid, 'resource_id': resource_id, 'normalized_unit_price': normalized, 'observed_at': observed_at}

    def evaluate_price_impact(self, resource_id, candidate_unit_price):
        from sodimac_reference import evaluate_price_impact as _evaluate
        if type(resource_id) is not int or resource_id <= 0:
            raise ValueError('Recurso inválido.')
        return _evaluate(self, resource_id, candidate_unit_price)

    def _priced_resource(self, resource_id):
        if type(resource_id) is not int or not 1 <= resource_id < 2**63:
            raise ValueError('Recurso inválido.')
        resource = self.db.execute('SELECT id,unit,price,supplier_id,active FROM resources WHERE id=?',
                                   (resource_id,)).fetchone()
        if not resource:
            raise ValueError('Recurso no encontrado.')
        return resource

    def record_supplier_offer(self, resource_id, supplier_id, sku, source, observed_on, package_quantity,
                              package_unit, published_price, currency, price_basis, terms=''):
        from supplier_pricing import PRICE_BASES, currency_code

        self.guard('catalog')
        if type(supplier_id) is not int or not 1 <= supplier_id < 2**63:
            raise ValueError('Proveedor inválido.')
        if price_basis not in PRICE_BASES:
            raise ValueError('Base de precio inválida.')
        if terms != '':
            terms = required(terms, 'Condiciones', 500)
        sku, source = required(sku, 'SKU o referencia', 100), required(source, 'Fuente', 250)
        observed_on = iso_date(observed_on)
        currency = currency_code(currency)
        package_unit = required(package_unit, 'Unidad de presentación', 20)
        package_quantity = str(amount(package_quantity, positive=True))
        published_price = str(amount(published_price, positive=True))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if not self._priced_resource(resource_id)['active']:
                raise ValueError('Selecciona un recurso activo.')
            supplier = self.db.execute("SELECT name FROM contacts WHERE id=? AND kind='Proveedor' AND active=1",
                                       (supplier_id,)).fetchone()
            if not supplier:
                raise ValueError('Selecciona un proveedor activo.')
            offer = self.db.execute(
                'INSERT INTO supplier_price_offers(resource_id,supplier_id,supplier_name,sku,source,observed_on,'
                'package_quantity,package_unit,published_price,currency,price_basis,terms,recorded_at,recorded_by) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (resource_id, supplier_id, supplier['name'], sku, source, observed_on, package_quantity, package_unit,
                 published_price, currency, price_basis, terms, now(), self.actor),
            ).lastrowid
            self.event('registrar oferta de proveedor', detail=f'{resource_id}: {offer}')
        return offer

    def supplier_offers(self, resource_id):
        from supplier_pricing import comparison_details

        self.guard('catalog')
        resource = self._priced_resource(resource_id)
        offers = self.rows(
            'SELECT o.*,c.active AS supplier_active FROM supplier_price_offers o '
            'JOIN contacts c ON c.id=o.supplier_id WHERE o.resource_id=? ORDER BY o.observed_on DESC,o.id DESC',
            (resource_id,),
        )
        return [comparison_details(offer, resource['unit'], resource['active']) for offer in offers]

    def _supplier_offer(self, resource_id, offer_id, resource):
        from supplier_pricing import comparison_details

        if type(offer_id) is not int or not 1 <= offer_id < 2**63:
            raise ValueError('Oferta inválida.')
        offer = self.db.execute(
            'SELECT o.*,c.active AS supplier_active FROM supplier_price_offers o '
            'JOIN contacts c ON c.id=o.supplier_id WHERE o.resource_id=? AND o.id=?', (resource_id, offer_id),
        ).fetchone()
        if not offer:
            raise ValueError('Oferta no disponible para este recurso.')
        result = comparison_details(dict(offer), resource['unit'], resource['active'])
        if result['catalog_price'] is None:
            raise ValueError('La oferta no se puede usar como costo del catálogo.')
        return result

    def supplier_offer_impact(self, resource_id, offer_id):
        self.guard('catalog')
        resource = self._priced_resource(resource_id)
        offer = self._supplier_offer(resource_id, offer_id, resource)
        return self.evaluate_price_impact(resource_id, offer['catalog_price'])

    def _record_resource_price_change(self, resource, new_price, new_unit, supplier_id, supplier_name, source,
                                      reason='', offer_id=None):
        return self.db.execute(
            'INSERT INTO resource_price_changes(resource_id,offer_id,old_price,new_price,old_unit,new_unit,'
            'previous_supplier_id,supplier_id,supplier_name,source,reason,changed_at,changed_by) '
            'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (resource['id'], offer_id, resource['price'], new_price, resource['unit'], new_unit,
             resource['supplier_id'], supplier_id, supplier_name, source, reason, now(), self.actor),
        ).lastrowid

    def resource_price_changes(self, resource_id):
        self.guard('catalog')
        self._priced_resource(resource_id)
        return self.rows('SELECT * FROM resource_price_changes WHERE resource_id=? ORDER BY id DESC', (resource_id,))

    def apply_supplier_offer(self, resource_id, offer_id, expected_unit, expected_current_price, reason=''):
        self.guard('catalog')
        if reason != '':
            reason = required(reason, 'Motivo', 250)
        expected_current_price = amount(expected_current_price)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            resource = self._priced_resource(resource_id)
            if resource['unit'] != expected_unit or Decimal(resource['price']) != expected_current_price:
                raise ValueError('Actualiza el precio y la unidad del recurso antes de confirmar la selección.')
            offer = self._supplier_offer(resource_id, offer_id, resource)
            new_price = offer['catalog_price']
            supplier_id = offer['supplier_id']
            self.db.execute('UPDATE resources SET price=?,supplier_id=? WHERE id=?',
                            (new_price, supplier_id, resource_id))
            change = self._record_resource_price_change(
                resource, new_price, resource['unit'], supplier_id, offer['supplier_name'], offer['source'],
                reason=reason, offer_id=offer_id,
            )
            self.event('seleccionar precio de proveedor', detail=f'{resource_id}: {change}')
        return change

    def save_resource(self, code, name, category, unit, price, active=True, rid=None, supplier_id=None):
        self.guard('catalog')
        name,unit = required(name,'Nombre'),required(unit,'Unidad',20)
        if category not in CATEGORIES:
            raise ValueError('Categoría inválida.')
        price = str(amount(price))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            code=self.validated_code(code,'resources','REC',rid)
            supplier_name = ''
            if supplier_id is not None:
                supplier = self.db.execute("SELECT name FROM contacts WHERE id=? AND kind='Proveedor' AND active=1",
                                           (supplier_id,)).fetchone()
                if not supplier:
                    raise ValueError('Selecciona un proveedor activo.')
                supplier_name = supplier['name']
            if rid is None:
                rid=self.db.execute('INSERT INTO resources(code,name,category,unit,price,active,supplier_id) VALUES(?,?,?,?,?,?,?)',
                                    (code,name,category,unit,price,int(active),supplier_id)).lastrowid
            else:
                previous = self._priced_resource(rid)
                self.db.execute('UPDATE resources SET code=?,name=?,category=?,unit=?,price=?,active=?,supplier_id=? WHERE id=?',
                                (code,name,category,unit,price,int(active),supplier_id,rid))
                if previous['unit'] != unit or Decimal(previous['price']) != Decimal(price):
                    self._record_resource_price_change(previous, price, unit, supplier_id, supplier_name, 'Edición manual')
            self.event('guardar recurso',detail=rid)
        return rid

    def items(self):
        self.guard()
        return self.rows("""SELECT i.*,(SELECT MIN(apu_id) FROM item_apus WHERE item_id=i.id) AS apu_id,
          (SELECT COUNT(*) FROM item_apus WHERE item_id=i.id) AS apu_count FROM items i ORDER BY code""")

    def save_item(self, code, name, description, unit, active=True, iid=None, create_apu=True):
        self.guard('catalog')
        name,description,unit=required(name,'Nombre'),required(description,'Descripción',500),required(unit,'Unidad',20)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            code=self.validated_code(code,'items','PAR',iid)
            if iid is None:
                iid=self.db.execute('INSERT INTO items(code,name,description,unit,active) VALUES(?,?,?,?,?)',
                                    (code,name,description,unit,int(active))).lastrowid
                if create_apu:
                    acode=self.generated_code('apu_catalog','APU')
                    aid=self.db.execute('INSERT INTO apu_catalog(code,name,unit,active) VALUES(?,?,?,?)',
                                        (acode,name,unit,int(active))).lastrowid
                    self.db.execute('INSERT INTO item_apus VALUES(?,?,?)',(iid,aid,'1'))
            else:
                old=self.db.execute('SELECT unit FROM items WHERE id=?',(iid,)).fetchone()
                if old['unit']!=unit and self.db.execute('SELECT 1 FROM item_apus WHERE item_id=?',(iid,)).fetchone():
                    raise ValueError('Desasocia los APU antes de cambiar la unidad de la partida.')
                self.db.execute('UPDATE items SET code=?,name=?,description=?,unit=?,active=? WHERE id=?',
                                (code,name,description,unit,int(active),iid))
            self.event('guardar partida',detail=iid)
        return iid

    def breakdown(self, iid):
        self.guard()
        lines=[]
        for apu in self.item_apus(iid):
            for row in self.apu_breakdown(apu['id']):
                row['consumption']=decimal_text(decimal_product(row['consumption'], apu['factor']))
                row['partial']=decimal_text(decimal_product(row['price'], row['consumption']))
                row['active']=int(bool(row['active'] and apu['active']))
                row['apu_code']=apu['code'];row['apu_name']=apu['name']
                lines.append(row)
        return lines

    def apu_cost(self, iid):
        return decimal_sum(x['partial'] for x in self.breakdown(iid))

    def single_apu(self, iid):
        links=self.item_apus(iid)
        item=self.db.execute('SELECT active FROM items WHERE id=?',(iid,)).fetchone()
        if not item or not item['active']:raise ValueError('La partida está inactiva.')
        if len(links)!=1:raise ValueError('Selecciona el APU concreto en el catálogo para editar sus recursos.')
        return links[0]['id']

    def set_component(self, iid, rid, consumption):
        self.guard('catalog')
        return self.set_apu_component(self.single_apu(iid),rid,consumption)

    def remove_component(self, iid, rid):
        self.guard('catalog')
        return self.remove_apu_component(self.single_apu(iid),rid)

    def guard_commercial(self):
        self.guard()
        if self.role() == 'Jefe de Terreno':
            raise PermissionError('Tu perfil no tiene acceso a información comercial.')

    def set_project_assignment(self, pid, worker_id, assigned):
        if not self.is_installation_owner(self.actor):
            raise PermissionError('Solo el propietario puede administrar asignaciones.')
        if type(pid) is not int or type(worker_id) is not int or type(assigned) is not bool:
            raise ValueError('Asignación inválida.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.cost_project(pid)
            worker = self.db.execute(
                'SELECT w.account FROM worker_enrollment w JOIN users u ON u.name=w.account '
                'WHERE w.id=? AND w.state=? AND u.role=?',
                (worker_id, 'active', 'Jefe de Terreno'),
            ).fetchone()
            if not worker:
                raise ValueError('Selecciona una cuenta activa de Jefe de Terreno.')
            account = worker['account']
            if assigned:
                existing = self.db.execute(
                    'SELECT 1 FROM project_assignments WHERE project_id=? AND account=?', (pid, account),
                ).fetchone()
                if not existing:
                    self.db.execute('INSERT INTO project_assignments(project_id,account) VALUES(?,?)',
                                    (pid, account))
            else:
                self.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?',
                                (pid, account))
            self.event('gestionar asignación de proyecto', detail=f'{pid}: {worker_id}: {assigned}')
        return True

    def project_assignments(self, pid):
        if not self.is_installation_owner(self.actor):
            raise PermissionError('Solo el propietario puede consultar asignaciones.')
        if type(pid) is not int:
            raise ValueError('Proyecto inválido.')
        self.cost_project(pid)
        return self.rows(
            'SELECT w.id AS worker_id, w.rut, w.first_name, w.last_name, w.email, w.account, '
            'CASE WHEN a.account IS NOT NULL THEN 1 ELSE 0 END AS assigned '
            'FROM worker_enrollment w '
            'JOIN users u ON u.name = w.account '
            'LEFT JOIN project_assignments a ON a.project_id = ? AND a.account = w.account '
            'WHERE w.state = ? AND u.role = ? '
            'ORDER BY w.first_name, w.last_name, w.id',
            (pid, 'active', 'Jefe de Terreno'),
        )

    def project_assignment_ids(self, pid):
        return [row['worker_id'] for row in self.project_assignments(pid) if row['assigned']]

    def budgets(self):
        self.guard_commercial()
        return self.rows('SELECT * FROM budgets ORDER BY id DESC')

    def budget_summaries(self):
        budgets=self.budgets()
        totals={row['id']:Decimal(0) for row in budgets}
        for line in self.rows('SELECT l.budget_id,l.quantity,l.unit_price,t.subtotal FROM budget_lines l LEFT JOIN issued_totals t ON t.line_id=l.id'):
            subtotal = line['subtotal'] if line['subtotal'] is not None else rounded(decimal_product(line['quantity'], line['unit_price']))
            bid = line['budget_id']
            totals[bid] = decimal_sum((totals[bid], subtotal))
        for budget in budgets:budget['total']=str(totals[budget['id']])
        return budgets

    def budget(self, bid):
        self.guard_commercial()
        row=self.db.execute('SELECT * FROM budgets WHERE id=?',(bid,)).fetchone()
        if not row:
            raise ValueError('Presupuesto no encontrado.')
        return dict(row)

    def lines(self, bid):
        self.guard_commercial()
        return self._budget_lines(bid)

    def _budget_lines(self, bid):
        lines=self.rows('SELECT l.*,t.subtotal AS frozen_subtotal FROM budget_lines l LEFT JOIN issued_totals t ON t.line_id=l.id WHERE budget_id=? ORDER BY l.id',(bid,))
        for line in lines:
            frozen=line.pop('frozen_subtotal')
            line['subtotal']=frozen if frozen is not None else str(rounded(decimal_product(line['quantity'], line['unit_price'])))
        return lines

    def total(self, bid):
        return decimal_sum(x['subtotal'] for x in self.lines(bid))

    def editable(self, bid):
        if self.budget(bid)['status']!='En elaboración':
            raise ValueError('Un presupuesto emitido es de solo lectura.')

    def save_budget(self, code, date, project, client='', bid=None, client_id=None):
        self.guard_commercial()
        project=required(project,'Trabajo / proyecto')
        date=iso_date(date)
        if not isinstance(client,str) or len(client)>180:
            raise ValueError('Cliente: máximo 180 caracteres.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            code=self.validated_code(code,'budgets','PRE',bid)
            snapshot={}
            if client_id is not None:
                contact=self.db.execute("SELECT * FROM contacts WHERE id=? AND kind='Cliente' AND active=1",(client_id,)).fetchone()
                if not contact:raise ValueError('Selecciona un cliente activo.')
                snapshot=dict(contact);client=snapshot['name']
            if bid is None:
                bid=self.db.execute("INSERT INTO budgets(code,date,project,client,status,client_id,client_snapshot) VALUES(?,?,?,?,'En elaboración',?,?)",(code,date,project,client.strip(),client_id,json.dumps(snapshot,ensure_ascii=False))).lastrowid
            else:
                self.editable(bid)
                self.db.execute('UPDATE budgets SET code=?,date=?,project=?,client=?,client_id=?,client_snapshot=? WHERE id=?',(code,date,project,client.strip(),client_id,json.dumps(snapshot,ensure_ascii=False),bid))
            self.event('guardar presupuesto',detail=bid)
        return bid

    def add_line(self, bid, iid, quantity):
        self.guard()
        quantity=str(amount(quantity,positive=True))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            item=self.db.execute('SELECT * FROM items WHERE id=?',(iid,)).fetchone()
            if not item or not item['active']:
                raise ValueError('Selecciona una partida activa.')
            links=self.item_apus(iid)
            if not links or any(not a['active'] or not self.apu_breakdown(a['id']) for a in links):
                raise ValueError('Cada APU asociado debe estar activo y contener recursos.')
            details=self.breakdown(iid)
            if not details or any(not r['active'] for r in details):
                raise ValueError('El APU debe contener recursos y todos deben estar activos.')
            self.db.execute('''INSERT INTO budget_lines(budget_id,item_id,code,name,unit,quantity,unit_price,breakdown)
              VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(budget_id,item_id) DO UPDATE SET
              code=excluded.code,name=excluded.name,unit=excluded.unit,quantity=excluded.quantity,
              unit_price=excluded.unit_price,breakdown=excluded.breakdown''',
              (bid,iid,item['code'],item['name'],item['unit'],quantity,decimal_text(decimal_sum(r['partial'] for r in details)),json.dumps(details,ensure_ascii=False)))
            self.event('agregar / actualizar partida de presupuesto',detail=bid)

    def remove_line(self,bid,lid):
        self.guard()
        with self.db:
            self.editable(bid)
            deleted = self.db.execute('DELETE FROM budget_lines WHERE id=? AND budget_id=?', (lid, bid))
            if deleted.rowcount != 1:
                raise ValueError('La línea no pertenece al presupuesto o ya no existe.')
            self.event('quitar partida de presupuesto',detail=bid)

    def issue(self,bid):
        self.guard()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            if not self.lines(bid):
                raise ValueError('Agrega al menos una partida antes de emitir.')
            for line in self.lines(bid):
                self.db.execute('INSERT INTO issued_totals VALUES(?,?)',(line['id'],line['subtotal']))
            budget=self.budget(bid)
            if not budget['client'].strip():raise ValueError('Asocia un cliente antes de emitir el presupuesto.')
            snapshot=json.loads(budget['client_snapshot'])
            if budget['client_id'] is not None:
                contact=self.db.execute("SELECT * FROM contacts WHERE id=? AND kind='Cliente' AND active=1",(budget['client_id'],)).fetchone()
                if not contact:raise ValueError('El cliente está inactivo. Revisa el borrador antes de emitir.')
                snapshot=dict(contact)
            snapshot['_issuer']=self.company()
            self.db.execute("UPDATE budgets SET status='Emitido',issued_at=?,client=?,client_snapshot=? WHERE id=?",(now(),snapshot.get('name',budget['client']),json.dumps(snapshot,ensure_ascii=False),bid))
            self.event('emitir presupuesto',detail=bid)

    def customer_document(self,bid):
        self.guard()
        b=self.budget(bid)
        if b['status']!='Emitido':raise ValueError('Emite el presupuesto antes de generar el documento del cliente.')
        client=json.loads(b['client_snapshot'])
        return {'code':b['code'],'date':b['date'],'project':b['project'],'client':client.get('name',b['client']),
          'tax_id':client.get('tax_id',''),'email':client.get('email',''),'phone':client.get('phone',''),'address':client.get('address',''),
          'issued_at':b['issued_at'],'total':str(self.total(bid)),
          'company':client.get('_issuer',{'name':'SEFEL Ingeniería & Construcción'}),
          'lines':[{key:r[key] for key in ('code','name','unit','quantity','unit_price','subtotal')} for r in self.lines(bid)]}

    def document_bytes(self,bid,content=None):
        self.guard()
        if self.budget(bid)['status']!='Emitido':raise ValueError('Emite el presupuesto antes de generar su documento.')
        with self.db:
            if content is not None:
                if not content.startswith(b'%PDF-') or len(content)>20_000_000:raise ValueError('Documento PDF inválido.')
                self.db.execute('INSERT OR IGNORE INTO customer_documents VALUES(?,?,?,?)',
                    (bid,content,hashlib.sha256(content).hexdigest(),now()))
                self.event('generar / recuperar PDF de cliente',detail=bid)
            row=self.db.execute('SELECT content,sha256 FROM customer_documents WHERE budget_id=?',(bid,)).fetchone()
        if row is None:
            return None
        stored = bytes(row['content'])
        if hashlib.sha256(stored).hexdigest() != row['sha256']:
            raise ValueError('El PDF almacenado no supera la verificación de integridad.')
        return stored

    def projects(self):
        self.guard()
        query = 'SELECT p.*,b.code,b.project,b.client FROM projects p JOIN budgets b ON b.id=p.budget_id'
        args = ()
        if self.role() == 'Jefe de Terreno':
            query += ' JOIN project_assignments a ON a.project_id=p.id WHERE a.account=?'
            args = (self.actor,)
        rows = self.rows(query + ' ORDER BY p.id DESC', args)
        for row in rows:row['project_code']=f"OBR-{row['id']:06d}"
        return rows

    def mark_sent(self,bid):
        self.guard_commercial()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.budget(bid)['status']!='Emitido':raise ValueError('Solo puedes registrar el envío de un presupuesto emitido.')
            if not self.db.execute('SELECT 1 FROM customer_documents WHERE budget_id=?',(bid,)).fetchone():raise ValueError('Genera primero el PDF del cliente.')
            self.db.execute('INSERT INTO projects(budget_id,state,updated_at) VALUES(?,?,?)',(bid,PROJECT_STATES[0],now()))
            self.event('registrar envío a cliente',detail=bid)

    def advance_project(self,pid,new_state):
        self.guard_commercial()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row=self.db.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if not row:raise ValueError('Proyecto no encontrado.')
            current=PROJECT_STATES.index(row['state'])
            if current==len(PROJECT_STATES)-1 or new_state!=PROJECT_STATES[current+1]:raise ValueError('El proyecto debe avanzar al siguiente estado del flujo.')
            self.db.execute('UPDATE projects SET state=?,updated_at=? WHERE id=?',(new_state,now(),pid))
            self.event('cambiar estado de proyecto',detail=f'{pid}: {new_state}')

    def cost_project(self,pid,write=False):
        self.guard()
        if self.role() == 'Jefe de Terreno' and not self.db.execute(
            'SELECT 1 FROM project_assignments WHERE project_id=? AND account=?', (pid, self.actor),
        ).fetchone():
            raise PermissionError('Proyecto no disponible para esta cuenta.')
        row=self.db.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
        if not row:raise ValueError('Proyecto no encontrado.')
        if write and row['state']==PROJECT_STATES[-1]:raise ValueError('El proyecto finalizado es de solo lectura.')
        return row

    def cost_summary(self,pid):
        project=self.cost_project(pid)
        planned={category:Decimal(0) for category in CATEGORIES}
        # Use the issued APU snapshots, never current master prices.
        for line in self._budget_lines(project['budget_id']):
            for component in json.loads(line['breakdown']):
                category = component['category']
                planned[category] = decimal_sum((planned[category], decimal_product(component['partial'], line['quantity'])))
        for row in self.rows('SELECT * FROM project_allocations WHERE project_id=?',(pid,)):
            planned[row['category']]=Decimal(row['amount'])
        spent={category:Decimal(0) for category in CATEGORIES}
        for row in self.expenses(pid):
            if row['void_reason'] is None:spent[row['category']]+=Decimal(row['amount'])
        committed={c:Decimal(0) for c in CATEGORIES}
        for row in self.commitments(pid):committed[row['category']]+=row['outstanding']
        result = []
        for category in CATEGORIES:
            allocated = rounded(planned[category])
            actual = spent[category]
            outstanding = committed[category]
            balance = decimal_sum((allocated, actual.copy_negate()))
            result.append({'category': category, 'planned': allocated, 'actual': actual,
                           'balance': balance, 'committed': outstanding,
                           'available': decimal_sum((balance, outstanding.copy_negate()))})
        return result

    def active_project_financials(self):
        """Sum recorded financials for approved and executing projects."""
        self.guard()
        active = [project for project in self.projects() if project['state'] in PROJECT_STATES[1:3]]
        categories = [row for project in active for row in self.cost_summary(project['id'])]
        totals = {key: decimal_sum(row[key] for row in categories)
                  for key in ('planned', 'actual', 'committed', 'balance', 'available')}
        return {'active_projects': len(active), 'has_recorded_expenses': totals['actual'] > 0, **totals}

    def set_allocations(self,pid,values):
        self.guard('catalog')
        if set(values)!=set(CATEGORIES):raise ValueError('Indica el presupuesto de cada categoría.')
        values={c:str(rounded(amount(values[c]))) for c in CATEGORIES}
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.cost_project(pid,write=True)
            for category,value in values.items():
                self.db.execute('INSERT INTO project_allocations VALUES(?,?,?) ON CONFLICT(project_id,category) DO UPDATE SET amount=excluded.amount',
                                (pid,category,value))
            self.event('ajustar presupuesto interno',detail=json.dumps({'project':pid,'values':values}))

    def expenses(self,pid):
        self.cost_project(pid)
        return self.rows('SELECT * FROM project_expenses WHERE project_id=? ORDER BY date DESC,id DESC',(pid,))

    def add_expense(self,pid,category,date,description,value,reference='',commitment_id=None):
        self.guard()
        if category not in CATEGORIES:raise ValueError('Categoría inválida.')
        description=required(description,'Detalle',250)
        reference=str(reference).strip()
        if len(reference)>180 or any(ord(c)<32 for c in reference):raise ValueError('Referencia inválida.')
        date=iso_date(date)
        value=rounded(amount(value,positive=True))
        if value<=0:raise ValueError('El gasto debe ser de al menos $0,01.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.cost_project(pid,write=True)
            if commitment_id is not None:
                commitment=next((r for r in self.commitments(pid) if r['id']==commitment_id),None)
                if not commitment or commitment['closed_reason'] is not None or commitment['category']!=category:
                    raise ValueError('Selecciona un compromiso abierto de la misma categoría y proyecto.')
                if value>commitment['outstanding']:raise ValueError('El pago supera el compromiso pendiente. Registra el exceso como gasto sin compromiso.')
            if self.cost_project(pid)['state']==PROJECT_STATES[0]:raise ValueError('Aprueba el proyecto antes de registrar gastos reales.')
            eid=self.db.execute('''INSERT INTO project_expenses(project_id,category,date,description,reference,amount,account,created_at)
              VALUES(?,?,?,?,?,?,?,?)''',(pid,category,date,description,reference,str(value),self.actor,now())).lastrowid
            if commitment_id is not None:self.db.execute('INSERT INTO expense_commitments VALUES(?,?)',(eid,commitment_id))
            self.event('registrar costo real',detail=f'{pid}: {eid}: {value}')
        return eid

    def void_expense(self,pid,eid,reason):
        self.guard();reason=required(reason,'Motivo',250)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.cost_project(pid,write=True)
            changed=self.db.execute('UPDATE project_expenses SET void_reason=?,voided_at=? WHERE id=? AND project_id=? AND void_reason IS NULL',
                                    (reason,now(),eid,pid)).rowcount
            if not changed:raise ValueError('El gasto no existe en este proyecto o ya fue anulado.')
            self.event('anular costo real',detail=f'{pid}: {eid}: {reason}')

    def seed_demo(self):
        self.guard('catalog')
        if self.resources() or self.items() or self.budgets():
            raise ValueError('Carga ejemplos únicamente en una base de negocio vacía.')
        steel=self.save_resource('DEMO-001','Perfil de acero DEMO','Material','kg','2000')
        labor=self.save_resource('DEMO-002','Soldador DEMO','Mano de obra','h','16000')
        equipment=self.save_resource('DEMO-003','Soldadora DEMO','Equipo','h','16000')
        item=self.save_item('P-DEMO-001','Estructura metálica DEMO','Caso ficticio para verificar APU de 22.000 CLP/m².','m²')
        for rid,qty in [(steel,'5'),(labor,'0.5'),(equipment,'0.25')]:
            self.set_component(item,rid,qty)

    def backup(self,path):
        self.guard('backup')
        path=Path(path)
        if path.resolve()==self.path.resolve():
            raise ValueError('El respaldo debe usar un archivo diferente.')
        target = sqlite3.connect(path)
        try:
            self.db.backup(target)
        finally:
            target.close()
        with self.db:
            self.event('crear respaldo')

    def close(self):
        self.db.close()


def default_path():
    return Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SEFEL'/'sefel.sqlite3'
