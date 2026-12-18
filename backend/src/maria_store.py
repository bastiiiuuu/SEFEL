"""MariaDB persistence adapter for the existing, tested business operations.

Schema creation/import is an offline provisioning step. Runtime credentials only
need data privileges on the dedicated SEFEL database. No FiveM schema is used.
"""
import json
import re
import secrets
import socket
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import pymysql
from core import Store, StoreBusyError


def mysql_sql(query):
    query=query.strip()
    if query=='BEGIN IMMEDIATE':return None
    if query.startswith('INSERT OR IGNORE INTO customer_documents'):
        query=query.replace('INSERT OR IGNORE','INSERT')+' ON DUPLICATE KEY UPDATE budget_id=budget_id'
    query=re.sub(r'ON CONFLICT\([^)]*\) DO UPDATE SET','ON DUPLICATE KEY UPDATE',query)
    query=re.sub(r'excluded\.(\w+)',r'VALUES(\1)',query)
    # SQL placeholders are outside string literals; REGEXP may contain literal '?'.
    parts=re.split(r"('(?:''|\\.|[^'])*')",query)
    return ''.join(part if i%2 else part.replace('?','%s') for i,part in enumerate(parts))


class Connection:
    def __init__(self,config):
        self.raw=pymysql.connect(host=config.get('host','127.0.0.1'),port=int(config.get('port',3306)),
          user=config['user'],password=config['password'],database=config['database'],charset='utf8mb4',
          autocommit=True,connect_timeout=5,read_timeout=20,write_timeout=20,cursorclass=pymysql.cursors.DictCursor)
        self.depth=0

    def execute(self,query,args=()):
        translated=mysql_sql(query);cursor=self.raw.cursor()
        if translated is None:return cursor
        try:cursor.execute(translated,args if args else None)
        except pymysql.IntegrityError as exc:
            cursor.close();raise sqlite3.IntegrityError('Restricción de integridad.') from exc
        except pymysql.OperationalError as exc:
            cursor.close()
            if exc.args == (1644, 'Entrada de bitácora inmutable'):
                raise ValueError('Entrada de bitácora inmutable.') from None
            if exc.args == (1644, 'Historial de precios inmutable'):
                raise ValueError('Historial de precios inmutable.') from None
            if exc.args == (1644, 'Historial de revisión de gasto inmutable'):
                raise ValueError('Historial de revisión de gasto inmutable.') from None
            if exc.args[0]==1644:raise ValueError('Documento emitido protegido.') from None
            raise
        return cursor

    def max_packet_bytes(self):
        with self.raw.cursor() as cursor:
            cursor.execute('SELECT @@session.max_allowed_packet AS packet_size')
            return cursor.fetchone()['packet_size']

    def statement_packet_bytes(self, query, parameters):
        with self.raw.cursor() as cursor:
            statement = cursor.mogrify(mysql_sql(query), parameters)
        return len(statement.encode(self.raw.encoding)) + 1

    @contextmanager
    def read_snapshot(self):
        if self.depth:
            raise RuntimeError('El respaldo requiere una conexión sin transacción activa.')
        with self.raw.cursor() as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
        self.depth += 1
        try:
            yield
        finally:
            self.depth -= 1
            self.raw.rollback()

    @contextmanager
    def stream_rows(self, query):
        with self.raw.cursor(pymysql.cursors.SSCursor) as cursor:
            cursor.execute(query)
            yield cursor

    def __enter__(self):
        if self.depth==0:self.raw.begin()
        self.depth+=1
        return self

    def __exit__(self,kind,value,traceback):
        self.depth-=1
        if self.depth==0:
            if kind:self.raw.rollback()
            else:self.raw.commit()

    def close(self):self.raw.close()


class MariaStore(Store):
    def __init__(self,config,cache_path,allow_legacy_export=False):
        if not re.fullmatch(r'sefel_[a-z0-9_]+',config['database']):
            raise ValueError('La base de SEFEL debe usar un nombre dedicado con prefijo sefel_.')
        self.path=Path(cache_path);self.db=Connection(config);self.actor=None
        self.device=socket.gethostname();self.dummy_salt=secrets.token_bytes(16)
        self.lock_name=config['database']+':business-operation'
        try:
            version=self.db.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version']
            if version!=6 and not (allow_legacy_export and version==5):raise ValueError('Esquema central no compatible.')
            locked = self.db.execute('SELECT GET_LOCK(?,10) AS acquired', (self.lock_name,)).fetchone()['acquired']
            if locked == 0:
                raise StoreBusyError('Servidor ocupado. Intenta nuevamente.')
            if locked != 1:
                raise ValueError('No se pudo comprobar el bloqueo de MariaDB.')
        except Exception:
            self.db.close();raise

    def backup(self,path):
        self.guard('backup')
        self._export_snapshot(path)
        with self.db:self.event('crear respaldo central')

    def _export_snapshot(self,path):
        """Internal maintenance hook; never available through the network API."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.touch(exist_ok=False)
        except FileExistsError:
            raise ValueError('Selecciona un archivo de respaldo nuevo.') from None
        try:
            target = Store(path)
            target.close()
            with self.db.read_snapshot():
                self._copy_snapshot_tables(path)
        except Exception:
            path.unlink(missing_ok=True)
            raise

    def _copy_snapshot_tables(self, path):
        schema_version = self.db.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version']
        available = {row['name'] for row in self.db.execute(
            "SELECT TABLE_NAME AS name FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_TYPE NOT IN ('VIEW','SYSTEM VIEW')"
        ).fetchall()}
        db = sqlite3.connect(path)
        try:
            db.execute('PRAGMA foreign_keys=OFF')
            tables = [row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )]
            if schema_version == 6:
                missing = set(tables) - available
                if missing:
                    raise ValueError('No se puede verificar el respaldo. Faltan tablas: ' + ', '.join(sorted(missing)))
                # The marker is recreated on import. Reset codes are intentionally transient.
                unexpected = available - set(tables) - {'sefel_metadata', 'worker_password_resets'}
                if unexpected:
                    raise ValueError('El respaldo lógico no admite estas tablas del servidor: '
                                     + ', '.join(sorted(unexpected)))
            else:
                from academic_features import TABLES
                tables = [table for table in tables if table in available and table not in TABLES]
            # Issued line inserts are protected once their budget exists.
            tables.sort(key=lambda name: name == 'budgets')
            with db:
                for table in tables:
                    if not re.fullmatch('[a-z_]+', table):
                        raise ValueError('Tabla no admitida.')
                    with self.db.stream_rows('SELECT * FROM ' + table) as rows:
                        names = [column[0] for column in rows.description]
                        if schema_version == 6:
                            expected = {column[1] for column in db.execute('PRAGMA table_info(' + table + ')')}
                            missing_columns = expected - set(names)
                            extra_columns = set(names) - expected
                            if missing_columns or extra_columns:
                                details = sorted(missing_columns | extra_columns)
                                raise ValueError('El respaldo lógico no admite el esquema de ' + table +
                                                 ': columnas incompatibles: ' + ', '.join(details))
                        columns = ','.join('"' + name.replace('"', '""') + '"' for name in names)
                        placeholders = ','.join('?' for _ in names)
                        db.executemany(f'INSERT INTO {table} ({columns}) VALUES ({placeholders})', rows)
            if schema_version == 5:
                for event in ('insert', 'update', 'delete'):
                    db.execute('DROP TRIGGER IF EXISTS frozen_totals_' + event)
                db.execute('PRAGMA user_version=5')
            if db.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('El respaldo no conserva todas las referencias.')
        finally:
            db.close()

    def close(self):
        try:self.db.execute('SELECT RELEASE_LOCK(?)',(self.lock_name,))
        finally:self.db.close()


def schema_from_sqlite(source):
    """Build a dedicated empty schema from the current version, before importing."""
    tables={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    statements=[];foreign_keys=[]
    for table in sorted(tables):
        columns=source.execute('PRAGMA table_info('+table+')').fetchall();definitions=[]
        primary=[c[1] for c in sorted(columns,key=lambda c:c[5]) if c[5]]
        for _,name,kind,notnull,default,pk in columns:
            if kind=='INTEGER':sqltype='BIGINT'
            elif kind=='REAL':sqltype='DOUBLE'
            elif kind=='BLOB':sqltype='LONGBLOB' if name=='content' else 'VARBINARY(128)'
            elif table in ('expense_receipts', 'project_documents') and name=='sha256':sqltype='CHAR(64)'
            elif table=='supplier_price_offers' and name=='observed_on':sqltype='CHAR(10)'
            elif table=='budget_quote_validity' and name in ('valid_from', 'valid_until'):sqltype='CHAR(10)'
            elif table=='financial_idempotency' and name in ('key_sha256', 'request_sha256'):sqltype='CHAR(64)'
            elif table=='financial_idempotency' and name=='operation':sqltype='VARCHAR(60)'
            elif table=='project_log_entries' and name=='author_account':sqltype='VARCHAR(180)'
            elif name in ('breakdown','client_snapshot'):sqltype='LONGTEXT'
            elif name in ('code','name','kind','category','role','unit','status','state') or (name in ('rut','account') and table in ('worker_enrollment','installation_owner','project_assignments','financial_idempotency')):
                sqltype='VARCHAR(180)' if name in ('name','account') else 'VARCHAR(60)'
            else:sqltype='VARCHAR(1000)'
            part='`'+name+'` '+sqltype
            if pk and len(primary)==1 and kind=='INTEGER' and table not in ('installation_owner', 'budget_revisions', 'quote_validity_settings', 'budget_quote_validity', 'expense_reviews'):part+=' NOT NULL AUTO_INCREMENT'
            elif notnull or pk:part+=' NOT NULL'
            if default is not None:part+=' DEFAULT '+str(default)
            definitions.append(part)
        if primary:definitions.append('PRIMARY KEY ('+','.join('`'+c+'`' for c in primary)+')')
        for index in source.execute('PRAGMA index_list('+table+')').fetchall():
            if index[2] and index[3]!='pk':
                names=[r[2] for r in source.execute('PRAGMA index_info('+index[1]+')')]
                definitions.append('UNIQUE ('+','.join('`'+n+'`' for n in names)+')')
        names={c[1] for c in columns}
        if 'active' in names:definitions.append('CHECK (active IN (0,1))')
        if 'category' in names:definitions.append("CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta'))")
        if table=='installation_owner':definitions.append('CHECK (id=1)')
        if table=='worker_enrollment':
            definitions.append("CHECK (state IN ('authorized','pending','active','disabled','revoked','rejected'))")
        if table=='budgets':definitions.append("CHECK (status IN ('En elaboración','Emitido'))")
        if table == 'budget_revisions':
            definitions.extend(('CHECK (root_id <= parent_id AND parent_id < budget_id)',
                                'KEY budget_revision_family (root_id, budget_id)'))
        if table == 'quote_validity_settings':
            definitions.extend(('CHECK (id=1)', 'CHECK (days>0)'))
        if table == 'budget_quote_validity':
            definitions.extend(('CHECK (days>0)', 'CHECK (valid_from <= valid_until)',
                                'KEY budget_quote_expiry (valid_until, budget_id)'))
        if table=='users':definitions.append("CHECK (role IN ('Administrador','Cargo Mayor','Jefe de Terreno'))")
        if table=='projects':definitions.append("CHECK (state IN ('Sin presupuesto','En elaboración','Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado'))")
        if table == 'project_progress_entries':
            definitions.append('KEY project_progress_history (project_id, budget_line_id, id)')
        if table == 'project_log_entries':
            definitions.extend(('CHECK (CHAR_LENGTH(body) BETWEEN 1 AND 1000)',
                                'KEY project_log_history (project_id, id)'))
        if table in ('expense_receipts', 'project_documents'):
            definitions.extend(("CHECK (media_type IN ('application/pdf','image/jpeg','image/png'))",
                                'CHECK (size_bytes BETWEEN 1 AND 10000000)',
                                'CHECK (CHAR_LENGTH(sha256)=64)'))
        if table in ('expense_receipt_chunks', 'project_document_chunks'):
            definitions.extend(('CHECK (part_number BETWEEN 0 AND 38)',
                                'CHECK (OCTET_LENGTH(content) BETWEEN 1 AND 262144)'))
        if table == 'supplier_price_offers':
            definitions.extend(("CHECK (price_basis IN ('neto','total','sin_confirmar'))", 'CHECK (CHAR_LENGTH(currency)=3)',
                                'KEY supplier_offer_history (resource_id, observed_on, id)'))
        if table == 'resource_price_changes':
            definitions.append('KEY resource_price_history (resource_id, id)')
        if table in ('supplier_price_offers', 'resource_price_changes'):
            sign = '>' if table == 'supplier_price_offers' else '>='
            for name in sorted(names & {'package_quantity', 'published_price', 'old_price', 'new_price'}):
                definitions.append(f"CHECK (`{name}` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`{name}` AS DECIMAL(30,8)){sign}0)")
        if table == 'expense_reviews':
            definitions.append("CHECK ((status='pendiente' AND reviewed_by IS NULL AND reviewed_at IS NULL AND reason='') "
                               "OR (status IN ('aprobado','rechazado') AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL "
                               "AND (status='aprobado' OR CHAR_LENGTH(reason)>0)))")
        if table == 'financial_idempotency':
            definitions.extend(("CHECK (operation IN ('add_expense','add_commitment'))",
                                'CHECK (CHAR_LENGTH(key_sha256)=64)', 'CHECK (CHAR_LENGTH(request_sha256)=64)',
                                'CHECK (result_id>0)'))
        for name in ('price','unit_price','amount','quantity','consumption'):
            if name in names:
                if table == 'budget_lines' and name == 'unit_price':
                    # Stored as decimal text: a valid APU product can exceed DECIMAL(30,8).
                    definitions.append("CONSTRAINT chk_budget_lines_unit_price_exact CHECK (`unit_price` REGEXP '^[0-9]+([.][0-9]+)?$')")
                    continue
                sign='>0' if name in ('quantity','consumption') or table=='project_expenses' else '>=0'
                definitions.append(f"CHECK (`{name}` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`{name}` AS DECIMAL(30,8)){sign})")
        statements.append('CREATE TABLE `'+table+'` ('+','.join(definitions)+') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin')
        for fk in source.execute('PRAGMA foreign_key_list('+table+')'):
            foreign_keys.append('ALTER TABLE `'+table+'` ADD FOREIGN KEY (`'+fk[3]+'`) REFERENCES `'+fk[2]+'` (`'+fk[4]+'`) ON DELETE RESTRICT ON UPDATE RESTRICT')
    return statements+foreign_keys


def protection_triggers():
    conditions={
      'budgets_update':('budgets','UPDATE',"OLD.status='Emitido'"),
      'budgets_delete':('budgets','DELETE',"OLD.status='Emitido'"),
      'lines_insert':('budget_lines','INSERT',"(SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'"),
      'lines_update':('budget_lines','UPDATE',"(SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido' OR (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'"),
      'lines_delete':('budget_lines','DELETE',"(SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido'"),
      'pdf_update':('customer_documents','UPDATE','TRUE'),
      'pdf_delete':('customer_documents','DELETE','TRUE'),
      'frozen_update':('issued_totals','UPDATE','TRUE'),
      'frozen_delete':('issued_totals','DELETE','TRUE'),
      'frozen_insert':('issued_totals','INSERT',"(SELECT b.status FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE l.id=NEW.line_id)='Emitido'"),
      'revision_update':('budget_revisions','UPDATE','TRUE'),
      'revision_delete':('budget_revisions','DELETE','TRUE'),
      'validity_update':('budget_quote_validity','UPDATE','TRUE'),
      'validity_delete':('budget_quote_validity','DELETE','TRUE')}
    statements = [f"CREATE TRIGGER protect_{name} BEFORE {event} ON {table} FOR EACH ROW BEGIN IF {condition} THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END" for name,(table,event,condition) in conditions.items()]
    for event in ('UPDATE', 'DELETE'):
        statements.append(
            f'CREATE TRIGGER keep_project_log_{event.lower()} BEFORE {event} ON project_log_entries FOR EACH ROW '
            "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Entrada de bitácora inmutable'",
        )
    for event in ('UPDATE', 'DELETE'):
        statements.append(f'CREATE TRIGGER keep_project_progress_{event.lower()} BEFORE {event} ON project_progress_entries FOR EACH ROW '
                          "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Avance físico inmutable'")
    for table in ('supplier_price_offers', 'resource_price_changes'):
        for event in ('UPDATE', 'DELETE'):
            statements.append(f'CREATE TRIGGER keep_{table}_{event.lower()} BEFORE {event} ON {table} FOR EACH ROW '
                              "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de precios inmutable'")
    for action, predicate in (
        ('UPDATE', "OLD.status<>'pendiente' OR NEW.status='pendiente' OR NEW.expense_id<>OLD.expense_id"),
        ('DELETE', 'TRUE'),
    ):
        statements.append(f'CREATE TRIGGER keep_expense_review_{action.lower()} BEFORE {action} ON expense_reviews '
                          f"FOR EACH ROW BEGIN IF {predicate} THEN SIGNAL SQLSTATE '45000' "
                          "SET MESSAGE_TEXT='Historial de revisión de gasto inmutable'; END IF; END")
    return statements
