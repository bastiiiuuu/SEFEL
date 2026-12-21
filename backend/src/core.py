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
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from attachment_integrity import verify_stored_attachment
from budget_sale_pricing import SALE_COLUMNS, calculate_classified_sale_pricing, calculate_sale_pricing, classified_document_lines, sale_amount
from customer_pdf_integrity import BOUNDED_PDF_CONTENT, matches_customer_pdf_hash, valid_customer_pdf

VERSION = '1.8.0-rc5'
CATEGORIES = ('Material', 'Mano de obra', 'Equipo', 'Herramienta')
ITERATIONS = 600_000
LOCKOUT_SECONDS = 8 * 60 * 60
ROLES = ('Administrador','Cargo Mayor','Jefe de Terreno')
PROJECT_STATES=('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')


class StoreBusyError(ValueError):
    """The store could not start an operation within its lock wait budget."""


class BudgetRevisionConflict(Exception):
    """A budget changed after the client read it."""


@dataclass(frozen=True)
class AttachmentScope:
    table: str
    scope_key: str
    chunks_table: str
    chunk_key: str


EXPENSE_RECEIPTS = AttachmentScope('expense_receipts', 'expense_id', 'expense_receipt_chunks', 'receipt_id')
PROJECT_DOCUMENTS = AttachmentScope('project_documents', 'project_id', 'project_document_chunks', 'document_id')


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
from business_rules import MONEY, catalog_unit_key, decimal_product, decimal_sum, decimal_text, rut, iso_date
from project_log_integrity import normalize_observation
from quote_validity import DEFAULT_QUOTE_VALIDITY_DAYS, validated_days, validity_dates, validity_status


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
          supplier_id INTEGER REFERENCES contacts(id),
          tax_treatment TEXT CHECK(tax_treatment IN ('creditable_included','full_cost')),
          cost_category TEXT CHECK(cost_category IN ('Mano de obra','Ingeniería')));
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
          client_snapshot TEXT NOT NULL DEFAULT '{}',
          sale_gross_override TEXT, sale_overhead TEXT, sale_pricing_snapshot TEXT);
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
        from project_draft_schema import upgrade_project_drafts
        upgrade_project_drafts(self.db)
        self.db.execute('''CREATE TABLE IF NOT EXISTS project_budget_links (
          project_id INTEGER NOT NULL REFERENCES projects(id),
          budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
          PRIMARY KEY(project_id, budget_id))''')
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
                CREATE TABLE IF NOT EXISTS project_progress_entries (
                    id INTEGER PRIMARY KEY,
                    project_id INTEGER NOT NULL REFERENCES projects(id),
                    budget_line_id INTEGER NOT NULL REFERENCES budget_lines(id),
                    account TEXT,
                    created_at TEXT NOT NULL,
                    progress TEXT NOT NULL,
                    observation TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS project_progress_history ON project_progress_entries(project_id, budget_line_id, id);
                CREATE TRIGGER IF NOT EXISTS keep_project_progress_update BEFORE UPDATE ON project_progress_entries
                    BEGIN SELECT RAISE(ABORT,'Avance físico inmutable'); END;
                CREATE TRIGGER IF NOT EXISTS keep_project_progress_delete BEFORE DELETE ON project_progress_entries
                    BEGIN SELECT RAISE(ABORT,'Avance físico inmutable'); END;
                CREATE TABLE IF NOT EXISTS project_log_entries (
                    id INTEGER PRIMARY KEY,
                    project_id INTEGER NOT NULL REFERENCES projects(id),
                    author TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 1000),
                    author_account TEXT
                );
                CREATE INDEX IF NOT EXISTS project_log_history ON project_log_entries(project_id, id);
                CREATE TRIGGER IF NOT EXISTS keep_project_log_update BEFORE UPDATE ON project_log_entries
                    BEGIN SELECT RAISE(ABORT,'Entrada de bitácora inmutable'); END;
                CREATE TRIGGER IF NOT EXISTS keep_project_log_delete BEFORE DELETE ON project_log_entries
                    BEGIN SELECT RAISE(ABORT,'Entrada de bitácora inmutable'); END;
            """)
            log_author = "SELECT 1 FROM pragma_table_info('project_log_entries') WHERE name='author_account'"
            if self.db.execute(log_author).fetchone() is None:
                with self.db:
                    self.db.execute('BEGIN IMMEDIATE')
                    if self.db.execute(log_author).fetchone() is None:
                        self.db.execute('ALTER TABLE project_log_entries ADD COLUMN author_account TEXT')
            self.db.execute("""CREATE TABLE IF NOT EXISTS expense_receipts (
                id INTEGER PRIMARY KEY,
                expense_id INTEGER NOT NULL REFERENCES project_expenses(id),
                file_name TEXT NOT NULL,
                media_type TEXT NOT NULL CHECK(media_type IN ('application/pdf','image/jpeg','image/png')),
                size_bytes INTEGER NOT NULL CHECK(size_bytes BETWEEN 1 AND 10000000),
                sha256 TEXT NOT NULL CHECK(length(sha256)=64),
                uploader TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(expense_id, sha256)
            )""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS expense_receipt_chunks (
                receipt_id INTEGER NOT NULL REFERENCES expense_receipts(id),
                part_number INTEGER NOT NULL CHECK(part_number BETWEEN 0 AND 38),
                content BLOB NOT NULL CHECK(length(content) BETWEEN 1 AND 262144),
                PRIMARY KEY (receipt_id, part_number)
            )""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS project_documents (
                id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id),
                file_name TEXT NOT NULL,
                media_type TEXT NOT NULL CHECK(media_type IN ('application/pdf','image/jpeg','image/png')),
                size_bytes INTEGER NOT NULL CHECK(size_bytes BETWEEN 1 AND 10000000),
                sha256 TEXT NOT NULL CHECK(length(sha256)=64),
                uploader TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(project_id, sha256)
            )""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS project_document_chunks (
                document_id INTEGER NOT NULL REFERENCES project_documents(id),
                part_number INTEGER NOT NULL CHECK(part_number BETWEEN 0 AND 38),
                content BLOB NOT NULL CHECK(length(content) BETWEEN 1 AND 262144),
                PRIMARY KEY (document_id, part_number)
            )""")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS budget_revisions (
                    budget_id INTEGER PRIMARY KEY REFERENCES budgets(id),
                    parent_id INTEGER NOT NULL REFERENCES budgets(id),
                    root_id INTEGER NOT NULL REFERENCES budgets(id),
                    created_at TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    CHECK(root_id <= parent_id AND parent_id < budget_id)
                );
                CREATE INDEX IF NOT EXISTS budget_revision_family ON budget_revisions(root_id, budget_id);
                CREATE TRIGGER IF NOT EXISTS keep_budget_revision_update BEFORE UPDATE ON budget_revisions
                    BEGIN SELECT RAISE(ABORT,'Vínculo de revisión inmutable'); END;
                CREATE TRIGGER IF NOT EXISTS keep_budget_revision_delete BEFORE DELETE ON budget_revisions
                    BEGIN SELECT RAISE(ABORT,'Vínculo de revisión inmutable'); END;
            """)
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
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS quote_validity_settings (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    days INTEGER NOT NULL CHECK(days>0)
                );
                CREATE TABLE IF NOT EXISTS budget_quote_validity (
                    budget_id INTEGER PRIMARY KEY REFERENCES budgets(id),
                    days INTEGER NOT NULL CHECK(days>0),
                    valid_from TEXT NOT NULL,
                    valid_until TEXT NOT NULL,
                    CHECK(valid_from <= valid_until)
                );
                CREATE INDEX IF NOT EXISTS budget_quote_expiry ON budget_quote_validity(valid_until, budget_id);
                CREATE TRIGGER IF NOT EXISTS keep_budget_validity_update BEFORE UPDATE ON budget_quote_validity
                    BEGIN SELECT RAISE(ABORT,'Vigencia emitida inmutable'); END;
                CREATE TRIGGER IF NOT EXISTS keep_budget_validity_delete BEFORE DELETE ON budget_quote_validity
                    BEGIN SELECT RAISE(ABORT,'Vigencia emitida inmutable'); END;
            """)
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS expense_reviews (
                    expense_id INTEGER PRIMARY KEY REFERENCES project_expenses(id),
                    status TEXT NOT NULL CHECK(status IN ('pendiente','aprobado','rechazado')),
                    reviewed_by TEXT,
                    reviewed_at TEXT,
                    reason TEXT NOT NULL DEFAULT '',
                    CHECK ((status='pendiente' AND reviewed_by IS NULL AND reviewed_at IS NULL AND reason='')
                        OR (status IN ('aprobado','rechazado') AND reviewed_by IS NOT NULL
                            AND reviewed_at IS NOT NULL AND (status='aprobado' OR length(reason)>0)))
                );
                CREATE TRIGGER IF NOT EXISTS keep_expense_review_update BEFORE UPDATE ON expense_reviews
                    WHEN OLD.status<>'pendiente' OR NEW.status='pendiente' OR NEW.expense_id<>OLD.expense_id
                    BEGIN SELECT RAISE(ABORT,'Historial de revisión de gasto inmutable'); END;
                CREATE TRIGGER IF NOT EXISTS keep_expense_review_delete BEFORE DELETE ON expense_reviews
                    BEGIN SELECT RAISE(ABORT,'Historial de revisión de gasto inmutable'); END;
            """)
            self.db.execute("""CREATE TABLE IF NOT EXISTS financial_idempotency (
                account TEXT NOT NULL,
                operation TEXT NOT NULL CHECK(operation IN ('add_expense','add_commitment')),
                key_sha256 TEXT NOT NULL CHECK(length(key_sha256)=64),
                request_sha256 TEXT NOT NULL CHECK(length(request_sha256)=64),
                project_id INTEGER NOT NULL REFERENCES projects(id),
                result_id INTEGER NOT NULL CHECK(result_id>0),
                created_at TEXT NOT NULL,
                PRIMARY KEY (account, operation, key_sha256)
            )""")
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
                    for column in SALE_COLUMNS:
                        if column not in columns:
                            self.db.execute(f'ALTER TABLE budgets ADD COLUMN {column} TEXT')
                    columns={r[1] for r in self.db.execute('PRAGMA table_info(resources)')}
                    if 'supplier_id' not in columns:self.db.execute('ALTER TABLE resources ADD COLUMN supplier_id INTEGER REFERENCES contacts(id)')
                    if 'tax_treatment' not in columns:self.db.execute("ALTER TABLE resources ADD COLUMN tax_treatment TEXT CHECK(tax_treatment IN ('creditable_included','full_cost'))")
                    if 'cost_category' not in columns:self.db.execute("ALTER TABLE resources ADD COLUMN cost_category TEXT CHECK(cost_category IN ('Mano de obra','Ingeniería'))")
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

    def global_search(self, term):
        """Buscar identificadores visibles sin devolver importes ni sugerencias ajenas."""
        self.guard()
        if not isinstance(term, str):
            raise ValueError('Ingresa un texto de búsqueda válido.')
        term = term.strip()
        if not 2 <= len(term) <= 100 or any(not char.isprintable() for char in term):
            raise ValueError('Busca entre 2 y 100 caracteres imprimibles.')
        if re.fullmatch(r'OBR-[0-9]{1,12}', term, re.IGNORECASE):
            project_id = int(term[4:])
            query = ("SELECT p.id,COALESCE(NULLIF(p.project_name,''),b.project) AS name FROM projects p LEFT JOIN budgets b ON b.id=p.budget_id ")
            args = []
            if self.role() == 'Jefe de Terreno':
                query += 'JOIN project_assignments a ON a.project_id=p.id AND a.account=? '
                args.append(self.actor)
            args.append(project_id)
            return [{'kind': 'project', 'id': row['id'], 'code': f"OBR-{row['id']:06d}", 'name': row['name']}
                    for row in self.rows(query + 'WHERE p.id=? LIMIT 1', args)]
        kinds = [('resource', 'resources'), ('item', 'items'), ('apu', 'apu_catalog')]
        if self.role() != 'Jefe de Terreno':
            kinds.append(('budget', 'budgets'))
        if self.role() != 'Jefe de Terreno':
            kinds.append(('contact', 'contacts'))
        groups = []
        for kind, table in kinds:
            name = 'project' if kind == 'budget' else 'name'
            if kind == 'contact':
                rows = self.rows("SELECT id,code,name,kind FROM contacts WHERE instr(lower(code),lower(?))>0 OR instr(lower(name),lower(?))>0 ORDER BY id DESC LIMIT 20", (term, term))
                groups.append([{'kind': 'contact', 'id': row['id'], 'code': row['code'], 'name': row['name'], 'contact_kind': row['kind']} for row in rows])
                continue
            rows = self.rows(f'SELECT id,code,{name} AS name FROM {table} '
                             f'WHERE (instr(lower(code),lower(?))>0 OR instr(lower({name}),lower(?))>0) '
                             'ORDER BY id DESC LIMIT 20', (term, term))
            groups.append([{'kind': kind, **row} for row in rows])
        query = ("SELECT p.id,COALESCE(b.code,'') AS code,COALESCE(NULLIF(p.project_name,''),b.project) AS name FROM projects p "
                 'LEFT JOIN budgets b ON b.id=p.budget_id ')
        args = []
        if self.role() == 'Jefe de Terreno':
            query += 'JOIN project_assignments a ON a.project_id=p.id AND a.account=? '
            args.append(self.actor)
        query += "WHERE instr(lower(COALESCE(b.code,'')),lower(?))>0 OR instr(lower(COALESCE(NULLIF(p.project_name,''),b.project)),lower(?))>0 ORDER BY p.id DESC LIMIT 20"
        args.extend((term, term))
        groups.append([{'kind': 'project', **{**row, 'code': f"OBR-{row['id']:06d}"}} for row in self.rows(query, args)])
        # Distribuir el límite entre categorías evita ocultar proyectos cuando abundan recursos.
        result = []
        for index in range(20):
            for group in groups:
                if index < len(group):
                    result.append(group[index])
                    if len(result) == 20:
                        return result
        return result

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
                         event, result, str(detail)[:1000 if event == 'cambiar estado de proyecto' else 300]))

    def role(self):
        if not self.actor:raise PermissionError('Inicia sesión para realizar esta operación.')
        return self._role_for_account(self.actor)

    def _role_for_account(self, account):
        user=self.db.execute('SELECT role,locked_until FROM users WHERE name=?',(account,)).fetchone()
        if not user or self.worker_is_disabled(account):raise PermissionError('La cuenta de la sesión no existe.')
        if user['locked_until']>time.time():raise PermissionError('Esta cuenta está bloqueada. Vuelve a iniciar sesión cuando sea habilitada.')
        return 'Administrador principal' if self.is_installation_owner(account) else user['role']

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

    def _guard_account_lock_target(self, name):
        target = self.db.execute('''SELECT u.role, o.id AS owner_id FROM users u
            LEFT JOIN installation_owner o ON o.account=u.name WHERE u.name=?''', (name,)).fetchone()
        if not target:
            raise ValueError('Cuenta no encontrada.')
        if ((target['role'] == 'Administrador' or target['owner_id'] is not None)
                and self.has_installation_owner() and not self.is_installation_owner(self.actor)):
            raise PermissionError('Solo el propietario puede gestionar el bloqueo de una cuenta administrativa.')

    def block_account(self,name):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.guard('security')
            if name == self.actor or self.is_installation_owner(name):
                raise ValueError('La cuenta propia o propietaria está protegida.')
            self._guard_account_lock_target(name)
            self.db.execute('UPDATE users SET locked_until=? WHERE name=?',(time.time()+LOCKOUT_SECONDS,name))
            self.event('bloquear cuenta 8 horas',detail=name)

    def unblock_account(self,name):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.guard('security')
            self._guard_account_lock_target(name)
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
        # The desktop client sends an empty category for a text-only search.
        if category == '':
            category = 'Todas'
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

    def search_sodimac_references(self, query, limit=30):
        self.guard('business')
        query = required(query, 'SKU o identificador de producto', 60)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('El límite debe estar entre 1 y 100.')
        matches = self.rows('''SELECT h.id,h.resource_id,r.code AS resource_code,r.name AS resource_name,
            h.source,h.product_id,h.sku_id,h.url,h.package_quantity,h.package_unit,h.target_unit,
            h.price_clp,h.normalized_unit_price,h.observed_at
            FROM price_reference_history h JOIN resources r ON r.id=h.resource_id
            WHERE h.sku_id=? OR h.product_id=? ORDER BY h.observed_at DESC,h.id DESC LIMIT ?''',
                            (query, query, limit))
        return {'mode': 'manual', 'live_status': 'not_configured', 'references': matches}

    def record_price_reference(self, resource_id, source, product_id, sku_id, url,
                               package_quantity, package_unit, price_clp):
        from sodimac_reference import normalize_unit_price, validate_url
        self.guard('catalog')
        if type(resource_id) is not int or resource_id <= 0:
            raise ValueError('Recurso inválido.')
        source = required(source, 'Fuente', 60)
        product_id = required(product_id, 'Producto', 60)
        sku_id = required(sku_id, 'SKU', 60)
        package_unit = required(package_unit, 'Unidad de presentación', 20)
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
        resource = self.db.execute('SELECT id,unit,price,supplier_id,active,category FROM resources WHERE id=?',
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

    def remove_catalog_record(self, catalog, record_id):
        """Remove an unused record; preserve and deactivate records referenced elsewhere."""
        self.guard('catalog')
        if catalog not in ('resources', 'items', 'apu_catalog') or type(record_id) is not int or record_id <= 0:
            raise ValueError('Registro de catálogo inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            lock = '' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE'
            if not self.db.execute(f'SELECT id FROM {catalog} WHERE id=?' + lock, (record_id,)).fetchone():
                raise ValueError('El registro de catálogo no existe.')
            dependencies = {
                'resources': (('components', 'resource_id'), ('apu_components', 'resource_id'),
                              ('supplier_price_offers', 'resource_id'), ('resource_price_changes', 'resource_id'),
                              ('price_reference_history', 'resource_id')),
                'items': (('apus', 'item_id'), ('item_apus', 'item_id'), ('budget_lines', 'item_id')),
                'apu_catalog': (('apu_components', 'apu_id'), ('item_apus', 'apu_id')),
            }
            referenced = any(self.db.execute(f'SELECT 1 FROM {table} WHERE {column}=? LIMIT 1',
                                             (record_id,)).fetchone() for table, column in dependencies[catalog])
            # Budget snapshots can outlive catalog links. Older APU snapshots do not
            # contain a stable APU id, so their dependencies cannot be ruled out.
            if not referenced and catalog == 'apu_catalog':
                referenced = bool(self.db.execute('SELECT 1 FROM budget_lines LIMIT 1').fetchone())
            if not referenced and catalog == 'resources':
                last_line = 0
                while not referenced:
                    rows = self.db.execute('SELECT id,breakdown FROM budget_lines WHERE id>? ORDER BY id LIMIT 128',
                                           (last_line,)).fetchall()
                    if not rows:
                        break
                    for row in rows:
                        last_line = row['id']
                        try:
                            parts = json.loads(row['breakdown'])
                            if not isinstance(parts, list) or not parts or any(not isinstance(part, dict) or
                                    type(part.get('id')) is not int or part['id'] <= 0 for part in parts):
                                referenced = True
                            else:
                                referenced = any(part['id'] == record_id for part in parts)
                        except (TypeError, ValueError):
                            referenced = True
                        if referenced:
                            break
            if not referenced:
                try:
                    self.db.execute(f'DELETE FROM {catalog} WHERE id=?', (record_id,))
                except sqlite3.IntegrityError:
                    referenced = True
            if referenced:
                self.db.execute(f'UPDATE {catalog} SET active=0 WHERE id=?', (record_id,))
                self.event('desactivar registro con dependencias', detail=f'{catalog}:{record_id}')
                return {'deleted': False, 'deactivated': True}
            self.event('eliminar registro de catálogo', detail=f'{catalog}:{record_id}')
            return {'deleted': True, 'deactivated': False}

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
                rid = self._insert_resource(code, name, category, unit, price, active, supplier_id)
            else:
                previous = self._priced_resource(rid)
                self.db.execute('UPDATE resources SET code=?,name=?,category=?,unit=?,price=?,active=?,supplier_id=? WHERE id=?',
                                (code,name,category,unit,price,int(active),supplier_id,rid))
                if previous['category'] != category:
                    self.db.execute('UPDATE resources SET tax_treatment=NULL,cost_category=NULL WHERE id=?', (rid,))
                if previous['unit'] != unit or Decimal(previous['price']) != Decimal(price):
                    self._record_resource_price_change(previous, price, unit, supplier_id, supplier_name, 'Edición manual')
            self.event('guardar recurso',detail=rid)
        return rid

    def _insert_resource(self, code, name, category, unit, price, active=True, supplier_id=None):
        return self.db.execute(
            'INSERT INTO resources(code,name,category,unit,price,active,supplier_id) VALUES(?,?,?,?,?,?,?)',
            (code, name, category, unit, price, int(active), supplier_id),
        ).lastrowid

    def preview_resource_import(self, content, file_format):
        from resource_import import read_resource_rows, resource_identity

        self.guard('catalog')
        report = read_resource_rows(content, file_format)
        existing = {
            resource_identity(row['name'], row['category'], row['unit'], row['price'])
            for row in self.rows('SELECT name,category,unit,price FROM resources WHERE supplier_id IS NULL')
        }
        for row in report['rows']:
            key = resource_identity(row['name'], row['category'], row['unit'], row['price'])
            if key in existing:
                report['errors'].append({'row': row['row'], 'message': 'El recurso ya existe en el catálogo.'})
        report['errors'].sort(key=lambda row: row['row'])
        report['sha256'] = hashlib.sha256(file_format.encode('ascii') + b'\0' + content).hexdigest()
        return report

    def confirm_resource_import(self, content, file_format, expected_digest):
        self.guard('catalog')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            report = self.preview_resource_import(content, file_format)
            if report['sha256'] != expected_digest:
                raise ValueError('Confirma el mismo archivo que revisaste en la vista previa.')
            if report['errors']:
                return {'created': [], 'errors': report['errors']}
            created = []
            codes = self._import_codes('resources', 'REC', len(report['rows']))
            for row, code in zip(report['rows'], codes, strict=True):
                rid = self._insert_resource(code, row['name'], row['category'], row['unit'], row['price'])
                created.append({'row': row['row'], 'id': rid, 'code': code})
            self.event('importar recursos', detail=f'{len(created)} recursos')
        return {'created': created, 'errors': []}

    def _import_codes(self, table, prefix, count):
        # The caller holds the business write transaction for the entire batch.
        first = int(self.generated_code(table, prefix).removeprefix(prefix + '-'))
        return (f'{prefix}-{number:06d}' for number in range(first, first + count))

    def items(self):
        self.guard()
        return self.rows("""SELECT i.*,(SELECT MIN(apu_id) FROM item_apus WHERE item_id=i.id) AS apu_id,
          (SELECT COUNT(*) FROM item_apus WHERE item_id=i.id) AS apu_count FROM items i ORDER BY code""")

    def preview_catalog_import(self, catalog, content, file_format):
        from catalog_import import import_plan

        self.guard('catalog')
        return import_plan(self, catalog, content, file_format)

    def confirm_catalog_import(self, catalog, content, file_format, expected_digest):
        self.guard('catalog')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            plan = self.preview_catalog_import(catalog, content, file_format)
            if plan['errors']:
                return {'created': [], 'errors': plan['errors']}
            if plan['sha256'] != expected_digest:
                raise ValueError('Confirma el mismo archivo y los registros relacionados de la vista previa.')
            created = []
            table, prefix = ('apu_catalog', 'APU') if catalog == 'apu' else ('items', 'PAR')
            codes = self._import_codes(table, prefix, len(plan['groups']))
            for group, code in zip(plan['groups'], codes, strict=True):
                if catalog == 'apu':
                    identifier = self._insert_apu(code, group['name'], group['unit'])
                    for link in group['links']:
                        self._write_apu_component(identifier, link['target_id'], link['quantity'])
                else:
                    identifier = self._insert_item(code, group['name'], group['description'], group['unit'])
                    for link in group['links']:
                        self._write_item_apu(identifier, link['target_id'], link['quantity'])
                created.append({'row': group['row'], 'reference': group['reference'], 'id': identifier,
                                'code': code, 'linked_rows': [link['row'] for link in group['links']]})
            self.event('importar catálogo', detail=f'{catalog}: {len(created)} registros')
        return {'created': created, 'errors': []}

    def _insert_item(self, code, name, description, unit, active=True):
        return self.db.execute('INSERT INTO items(code,name,description,unit,active) VALUES(?,?,?,?,?)',
                               (code, name, description, unit, int(active))).lastrowid

    def save_item(self, code, name, description, unit, active=True, iid=None, create_apu=True):
        self.guard('catalog')
        name,description,unit=required(name,'Nombre'),required(description,'Descripción',500),required(unit,'Unidad',20)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            code=self.validated_code(code,'items','PAR',iid)
            if iid is None:
                iid = self._insert_item(code, name, description, unit, active)
                if create_apu:
                    acode=self.generated_code('apu_catalog','APU')
                    aid = self._insert_apu(acode, name, unit, active)
                    self._write_item_apu(iid, aid, '1')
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

    def delete_draft_budget(self, bid):
        self.guard_commercial()
        if type(bid) is not int or bid <= 0:
            raise ValueError('Presupuesto inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            lock = '' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE'
            row = self.db.execute('SELECT status FROM budgets WHERE id=?' + lock, (bid,)).fetchone()
            if not row:
                raise ValueError('Presupuesto no encontrado.')
            if row['status'] != 'En elaboración':
                raise ValueError('Solo se pueden eliminar borradores.')
            dependencies = (('budget_lines', 'budget_id'), ('projects', 'budget_id'),
                            ('project_budget_links', 'budget_id'), ('customer_documents', 'budget_id'),
                            ('budget_quote_validity', 'budget_id'), ('budget_revisions', 'budget_id'),
                            ('budget_revisions', 'parent_id'), ('budget_revisions', 'root_id'))
            if any(self.db.execute(f'SELECT 1 FROM {table} WHERE {column}=? LIMIT 1', (bid,)).fetchone()
                   for table, column in dependencies):
                raise ValueError('El borrador tiene dependencias y no puede eliminarse.')
            try:
                self.db.execute('DELETE FROM budgets WHERE id=?', (bid,))
            except sqlite3.IntegrityError:
                raise ValueError('El borrador tiene dependencias y no puede eliminarse.') from None
            self.event('eliminar borrador de presupuesto', detail=bid)
        return {'deleted': True}

    def budget(self, bid):
        self.guard_commercial()
        if type(bid) is not int or not 1 <= bid < 2**63:
            raise ValueError('Presupuesto inválido.')
        row=self.db.execute('SELECT * FROM budgets WHERE id=?',(bid,)).fetchone()
        if not row:
            raise ValueError('Presupuesto no encontrado.')
        return dict(row)

    def lines(self, bid):
        self.guard_commercial()
        lines = self._budget_lines(bid)
        if self.budget(bid)['status'] == 'En elaboración':
            for line in lines:
                parts = json.loads(line['breakdown'])
                for part in parts:
                    self._default_budget_tax(part)
                line['breakdown'] = json.dumps(parts, ensure_ascii=False)
        return lines

    @staticmethod
    def _default_budget_tax(part):
        # Estimación por defecto: materiales con IVA incluido y recuperable;
        # los demás recursos usan costo completo. Se respeta toda elección previa.
        if not part.get('tax_treatment'):
            part['tax_treatment'] = 'creditable_included' if part.get('category') == 'Material' else 'full_cost'
        if part.get('category') == 'Mano de obra' and not part.get('cost_category'):
            part['cost_category'] = 'Mano de obra'

    def _budget_lines(self, bid):
        lines=self.rows('SELECT l.*,t.subtotal AS frozen_subtotal FROM budget_lines l LEFT JOIN issued_totals t ON t.line_id=l.id WHERE budget_id=? ORDER BY l.id',(bid,))
        for line in lines:
            frozen=line.pop('frozen_subtotal')
            line['subtotal']=frozen if frozen is not None else str(rounded(decimal_product(line['quantity'], line['unit_price'])))
        return lines

    def total(self, bid):
        return decimal_sum(x['subtotal'] for x in self.lines(bid))

    def budget_sale_pricing(self, bid):
        budget = self.budget(bid)
        if budget['status'] == 'Emitido':
            snapshot = budget['sale_pricing_snapshot']
            return json.loads(snapshot) if snapshot is not None else None
        lines = self.lines(bid)
        # Drafts with any tax classification must have all components classified.
        # Legacy drafts remain on the old path until the client/server transition is complete.
        if any('tax_treatment' in component for line in lines for component in json.loads(line['breakdown'])):
            return self.budget_classified_sale_pricing(bid)
        return calculate_sale_pricing(self.total(bid), budget['sale_overhead'], budget['sale_gross_override'])

    def budget_tax_components(self, bid):
        self.guard_commercial()
        self.budget(bid)
        components = {}
        for line in self.lines(bid):
            for item in json.loads(line['breakdown']):
                resource_id = item['id']
                treatment = item.get('tax_treatment')
                if resource_id not in components:
                    components[resource_id] = {'id': resource_id, 'name': item['name'],
                                               'category': item['category'], 'tax_treatment': treatment,
                                               'cost_category': item.get('cost_category', item['category'])}
                else:
                    if components[resource_id]['tax_treatment'] != treatment:
                        components[resource_id]['tax_treatment'] = None
                    if components[resource_id]['cost_category'] != item.get('cost_category', item['category']):
                        components[resource_id]['cost_category'] = None
        return list(components.values())

    def set_budget_component_tax(self, bid, resource_id, treatment):
        """Classify this draft and remember the explicit choice for future lines."""
        self.guard_commercial()
        if type(resource_id) is not int or resource_id < 1:
            raise ValueError('Recurso inválido.')
        if treatment not in ('creditable_included', 'full_cost'):
            raise ValueError('Selecciona un tratamiento tributario válido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            changed = 0
            for line in self.lines(bid):
                components = json.loads(line['breakdown'])
                affected = False
                for component in components:
                    if component.get('id') == resource_id:
                        component['tax_treatment'] = treatment
                        affected = True
                if affected:
                    self.db.execute('UPDATE budget_lines SET breakdown=? WHERE id=? AND budget_id=?',
                                    (json.dumps(components, ensure_ascii=False), line['id'], bid))
                    changed += 1
            if not changed:
                raise ValueError('El recurso no está en este presupuesto.')
            self.guard('catalog')
            self.db.execute('UPDATE resources SET tax_treatment=? WHERE id=?', (treatment, resource_id))
            self.event('clasificar costo de presupuesto', detail=f'{bid}: {resource_id}: {treatment}')

    def set_budget_component_category(self, bid, resource_id, cost_category):
        """Classify this draft and remember the category for future lines."""
        self.guard_commercial()
        if type(resource_id) is not int or resource_id < 1:
            raise ValueError('Recurso inválido.')
        if cost_category not in ('Mano de obra', 'Ingeniería'):
            raise ValueError('Selecciona mano de obra o ingeniería.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            changed = 0
            for line in self.lines(bid):
                components = json.loads(line['breakdown'])
                affected = False
                for component in components:
                    if component.get('id') == resource_id:
                        if component.get('category') != 'Mano de obra':
                            raise ValueError('Solo un recurso de mano de obra puede clasificarse como ingeniería.')
                        component['cost_category'] = cost_category
                        affected = True
                if affected:
                    self.db.execute('UPDATE budget_lines SET breakdown=? WHERE id=? AND budget_id=?',
                                    (json.dumps(components, ensure_ascii=False), line['id'], bid))
                    changed += 1
            if not changed:
                raise ValueError('El recurso no está en este presupuesto.')
            self.guard('catalog')
            self.db.execute('UPDATE resources SET cost_category=? WHERE id=?', (cost_category, resource_id))
            self.event('clasificar tipo de costo', detail=f'{bid}: {resource_id}: {cost_category}')

    def budget_classified_sale_pricing(self, bid):
        """Calculate from saved component snapshots, requiring every tax basis."""
        budget = self.budget(bid)
        if budget['status'] != 'En elaboración':
            raise ValueError('El cálculo de prueba solo está disponible para borradores.')
        components = []
        for line in self.lines(bid):
            try:
                parts = json.loads(line['breakdown'])
                if not isinstance(parts, list) or not parts or decimal_sum(part['partial'] for part in parts) != Decimal(line['unit_price']):
                    raise ValueError()
                components.extend({**component, 'quantity': line['quantity']} for component in parts)
            except (ValueError, TypeError, KeyError, ArithmeticError):
                raise ValueError('Los costos guardados de una partida no son coherentes. Vuelve a agregarla y revisa el presupuesto.') from None
        return calculate_classified_sale_pricing(components, budget['sale_overhead'] or '0',
                                                 budget['sale_gross_override'])

    def set_budget_sale_pricing(self, bid, gross_total, overhead):
        return self._save_sale_pricing(bid, gross_total, overhead, require_tax_basis=False)

    def set_classified_sale_pricing(self, bid, gross_total, overhead):
        return self._save_sale_pricing(bid, gross_total, overhead, require_tax_basis=True)

    def _save_sale_pricing(self, bid, gross_total, overhead, *, require_tax_basis):
        self.guard_commercial()
        gross = sale_amount(gross_total) if gross_total is not None else None
        overhead = sale_amount(overhead)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            self.db.execute('UPDATE budgets SET sale_gross_override=?,sale_overhead=? WHERE id=?',
                            (gross, overhead, bid))
            # Validate the updated amounts in this transaction so an incomplete
            # classification rolls back both the draft and its revision.
            if require_tax_basis and self.db.execute(
                'SELECT 1 FROM budget_lines WHERE budget_id=? LIMIT 1', (bid,)
            ).fetchone():
                pricing = self.budget_classified_sale_pricing(bid)
            else:
                pricing = self.budget_sale_pricing(bid)
            self.event('editar precio de venta del presupuesto', detail=bid)
            return pricing

    def editable(self, bid):
        # Serialize all budget writes on the same header before checking the
        # client's revision, including across independent API processes.
        suffix = '' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE'
        self.db.execute('SELECT id FROM budgets WHERE id=?' + suffix, (bid,)).fetchone()
        budget = self.budget(bid)
        expected = getattr(self, '_expected_budget_revision', None)
        if expected is not None:
            from wire import encode
            snapshot = json.dumps(encode([budget, self.lines(bid)]), sort_keys=True,
                                  ensure_ascii=False, separators=(',', ':'))
            current = 'budget-' + hashlib.sha256(snapshot.encode('utf-8')).hexdigest()
            if not hmac.compare_digest(current, expected):
                raise BudgetRevisionConflict()
        if budget['status']!='En elaboración':
            raise ValueError('Un presupuesto emitido es de solo lectura.')

    def _budget_client(self, client, client_id):
        if client_id is None:
            return client.strip(), '{}'
        contact = self.db.execute(
            "SELECT * FROM contacts WHERE id=? AND kind='Cliente' AND active=1", (client_id,),
        ).fetchone()
        if not contact:
            raise ValueError('Selecciona un cliente activo.')
        return contact['name'].strip(), json.dumps(dict(contact), ensure_ascii=False)

    def _insert_budget_draft(self, code, date, project, client, client_id, snapshot):
        return self.db.execute(
            "INSERT INTO budgets(code,date,project,client,status,client_id,client_snapshot) "
            "VALUES(?,?,?,?,'En elaboración',?,?)",
            (code, date, project, client, client_id, snapshot),
        ).lastrowid

    def save_budget(self, code, date, project, client='', bid=None, client_id=None):
        self.guard_commercial()
        project=required(project,'Trabajo / proyecto')
        date=iso_date(date)
        if not isinstance(client,str) or len(client)>180:
            raise ValueError('Cliente: máximo 180 caracteres.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if bid is not None:
                self.editable(bid)
            code=self.validated_code(code,'budgets','PRE',bid)
            client, snapshot = self._budget_client(client, client_id)
            if bid is None:
                bid = self._insert_budget_draft(code, date, project, client, client_id, snapshot)
            else:
                self.db.execute('UPDATE budgets SET code=?,date=?,project=?,client=?,client_id=?,client_snapshot=? WHERE id=?',(code,date,project,client,client_id,snapshot,bid))
            self.event('guardar presupuesto',detail=bid)
        return bid

    def create_budget_revision(self, source_bid, date):
        self.guard_commercial()
        if type(source_bid) is not int or not 1 <= source_bid < 2**63:
            raise ValueError('Presupuesto de origen inválido.')
        date = iso_date(date)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            source = self.budget(source_bid)
            if source['status'] != 'Emitido':
                raise ValueError('Selecciona un presupuesto emitido para crear una revisión.')
            root = self._budget_family_root(source_bid)
            code = self.validated_code(None, 'budgets', 'PRE')
            bid = self.db.execute(
                "INSERT INTO budgets(code,date,project,client,status,client_id,client_snapshot,sale_gross_override,sale_overhead) "
                "SELECT ?,?,project,client,'En elaboración',client_id,client_snapshot,sale_gross_override,sale_overhead FROM budgets WHERE id=?",
                (code, date, source_bid),
            ).lastrowid
            self.db.execute(
                'INSERT INTO budget_lines(budget_id,item_id,code,name,unit,quantity,unit_price,breakdown) '
                'SELECT ?,item_id,code,name,unit,quantity,unit_price,breakdown '
                'FROM budget_lines WHERE budget_id=? ORDER BY id', (bid, source_bid),
            )
            self.db.execute('INSERT INTO budget_revisions VALUES(?,?,?,?,?)',
                            (bid, source_bid, root, now(), self.actor))
            self.event('crear revisión de presupuesto', detail=f'{source_bid}: {bid}')
        return bid

    def _budget_family_root(self, bid):
        link = self.db.execute('SELECT root_id FROM budget_revisions WHERE budget_id=?', (bid,)).fetchone()
        return link['root_id'] if link is not None else bid

    def budget_revision_history(self, bid):
        self.budget(bid)
        root = self._budget_family_root(bid)
        return self.rows(
            'SELECT b.id,b.code,b.date,b.status,b.issued_at,r.parent_id,r.created_at,r.created_by '
            'FROM budgets b LEFT JOIN budget_revisions r ON r.budget_id=b.id '
            'WHERE b.id=? OR r.root_id=? ORDER BY b.id', (root, root),
        )

    def update_revision_quantity(self, bid, line_id, quantity):
        self.guard_commercial()
        quantity = str(amount(quantity, positive=True))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            if self._budget_family_root(bid) == bid:
                raise ValueError('Selecciona un borrador de revisión.')
            line = self.db.execute('SELECT id FROM budget_lines WHERE id=? AND budget_id=?', (line_id, bid)).fetchone()
            if line is None:
                raise ValueError('La línea no pertenece a esta revisión.')
            self._set_revision_line_quantity(bid, line_id, quantity)

    def _set_revision_line_quantity(self, bid, line_id, quantity):
        self.db.execute('UPDATE budget_lines SET quantity=? WHERE id=? AND budget_id=?', (quantity, line_id, bid))
        self.event('ajustar cantidad de revisión', detail=f'{bid}: {line_id}')

    def duplicate_budget(self, source_bid, date):
        self.guard_commercial()
        if type(source_bid) is not int or source_bid <= 0:
            raise ValueError('Presupuesto de origen inválido.')
        date = iso_date(date)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            source = self.budget(source_bid)
            original_lines = self.rows(
                'SELECT item_id,unit,quantity FROM budget_lines WHERE budget_id=? ORDER BY id', (source_bid,),
            )
            code = self.validated_code(None, 'budgets', 'PRE')
            client, snapshot = self._budget_client(source['client'], source['client_id'])
            bid = self._insert_budget_draft(code, date, source['project'], client, source['client_id'], snapshot)
            for line in original_lines:
                quantity = str(amount(line['quantity'], positive=True))
                self._write_budget_line(bid, line['item_id'], quantity, expected_unit=line['unit'])
            self.event('duplicar presupuesto', detail=f'{source_bid}: {bid}')
        return bid

    def add_line(self, bid, iid, quantity):
        self.guard()
        quantity=str(amount(quantity,positive=True))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            revision_line = self.db.execute(
                'SELECT l.id FROM budget_lines l JOIN budget_revisions r ON r.budget_id=l.budget_id '
                'WHERE l.budget_id=? AND l.item_id=?', (bid, iid),
            ).fetchone()
            if revision_line is not None:
                self._set_revision_line_quantity(bid, revision_line['id'], quantity)
                return
            self._write_budget_line(bid, iid, quantity)
            self.event('agregar / actualizar partida de presupuesto',detail=bid)

    def _write_budget_line(self, bid, iid, quantity, *, expected_unit=None):
        item=self.db.execute('SELECT * FROM items WHERE id=?',(iid,)).fetchone()
        if not item or not item['active']:
            raise ValueError('Selecciona una partida activa.')
        if expected_unit is not None and catalog_unit_key(item['unit']) != catalog_unit_key(expected_unit):
            raise ValueError(f'La unidad de la partida {item["code"]} cambió desde el presupuesto original.')
        links=self.item_apus(iid)
        if not links or any(not a['active'] or not self.apu_breakdown(a['id']) for a in links):
            raise ValueError('Cada APU asociado debe estar activo y contener recursos.')
        details=self.breakdown(iid)
        if not details or any(not r['active'] for r in details):
            raise ValueError('El APU debe contener recursos y todos deben estar activos.')
        for resource in details:
            treatment = resource.pop('tax_treatment', None)
            cost_category = resource.pop('cost_category', None)
            if treatment is not None:
                resource['tax_treatment'] = treatment
            if resource['category'] == 'Mano de obra' and cost_category is not None:
                resource['cost_category'] = cost_category
            self._default_budget_tax(resource)
        self.db.execute('''INSERT INTO budget_lines(budget_id,item_id,code,name,unit,quantity,unit_price,breakdown)
              VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(budget_id,item_id) DO UPDATE SET
              code=excluded.code,name=excluded.name,unit=excluded.unit,quantity=excluded.quantity,
              unit_price=excluded.unit_price,breakdown=excluded.breakdown''',
              (bid,iid,item['code'],item['name'],item['unit'],quantity,decimal_text(decimal_sum(r['partial'] for r in details)),json.dumps(details,ensure_ascii=False)))

    def remove_line(self,bid,lid):
        self.guard()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.editable(bid)
            deleted = self.db.execute('DELETE FROM budget_lines WHERE id=? AND budget_id=?', (lid, bid))
            if deleted.rowcount != 1:
                raise ValueError('La línea no pertenece al presupuesto o ya no existe.')
            self.event('quitar partida de presupuesto',detail=bid)

    def issue(self,bid):
        self.guard()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._issue_budget(bid)

    def issue_classified(self, bid):
        self.guard_commercial()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._issue_budget(bid, require_tax_basis=True)

    def issue_classified_with_validity(self, bid, valid_from, days):
        """Emit a quote with a specifically confirmed validity interval."""
        self.guard_commercial()
        days = validated_days(days)
        start, last_day = validity_dates(valid_from, days)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._issue_budget(bid, require_tax_basis=True)
            self.db.execute('INSERT INTO budget_quote_validity(budget_id,days,valid_from,valid_until) VALUES(?,?,?,?)',
                            (bid, days, start, last_day))
            self.event('fijar vigencia de cotización', detail=f'{bid}: {start} - {last_day}')

    def _issue_budget(self, bid, require_tax_basis=False):
        self.editable(bid)
        lines = self.lines(bid)
        if not lines:
            raise ValueError('Agrega al menos una partida antes de emitir.')
        legacy_pricing = False
        try:
            self.budget_classified_sale_pricing(bid)
        except ValueError:
            if require_tax_basis:
                raise
            legacy_pricing = True
        # El PDF emitido debe conservar las mismas estimaciones que el cálculo.
        if not legacy_pricing:
            for line in lines:
                self.db.execute('UPDATE budget_lines SET breakdown=? WHERE id=? AND budget_id=?',
                                (line['breakdown'], line['id'], bid))
        for line in lines:
            self.db.execute('INSERT INTO issued_totals VALUES(?,?)',(line['id'],line['subtotal']))
        budget=self.budget(bid)
        if not budget['client'].strip():raise ValueError('Asocia un cliente antes de emitir el presupuesto.')
        snapshot=json.loads(budget['client_snapshot'])
        if budget['client_id'] is not None:
            contact=self.db.execute("SELECT * FROM contacts WHERE id=? AND kind='Cliente' AND active=1",(budget['client_id'],)).fetchone()
            if not contact:raise ValueError('El cliente está inactivo. Revisa el borrador antes de emitir.')
            snapshot=dict(contact)
        snapshot['_issuer']=self.company()
        snapshot['_issuer'].update(name='SEFEL LTDA.', email='sefel.ltda@gmail.com')
        pricing = (calculate_sale_pricing(self.total(bid), budget['sale_overhead'], budget['sale_gross_override'])
                   if legacy_pricing else self.budget_sale_pricing(bid))
        self.db.execute(
            "UPDATE budgets SET status='Emitido',issued_at=?,client=?,client_snapshot=?,sale_pricing_snapshot=? WHERE id=?",
            (now(), snapshot.get('name',budget['client']), json.dumps(snapshot,ensure_ascii=False), json.dumps(pricing), bid),
        )
        self.event('emitir presupuesto',detail=bid)

    def quote_validity_days(self):
        self.guard_commercial()
        row = self.db.execute('SELECT days FROM quote_validity_settings WHERE id=1').fetchone()
        return DEFAULT_QUOTE_VALIDITY_DAYS if row is None else row['days']

    def set_quote_validity_days(self, days):
        self.guard('company')
        days = validated_days(days)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('INSERT INTO quote_validity_settings(id,days) VALUES(1,?) '
                            'ON CONFLICT(id) DO UPDATE SET days=excluded.days', (days,))
            self.event('configurar vigencia de cotizaciones', detail=days)
        return days

    def issue_quote_with_validity(self, bid, valid_from, expected_days):
        self.guard_commercial()
        expected_days = validated_days(expected_days)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            days = self.quote_validity_days()
            if days != expected_days:
                raise ValueError('La vigencia configurada cambió. Revisa el plazo antes de emitir.')
            start, last_day = validity_dates(valid_from, days)
            self._issue_budget(bid)
            self.db.execute('INSERT INTO budget_quote_validity(budget_id,days,valid_from,valid_until) VALUES(?,?,?,?)',
                            (bid, days, start, last_day))
            self.event('fijar vigencia de cotización', detail=f'{bid}: {start} - {last_day}')

    def _recorded_quote_validity(self, bid):
        return self.db.execute('SELECT days,valid_from,valid_until FROM budget_quote_validity WHERE budget_id=?',
                               (bid,)).fetchone()

    def quote_validity(self, bid, as_of, warning_days):
        self.budget(bid)
        as_of = date.fromisoformat(iso_date(as_of))
        warning_days = validated_days(warning_days, minimum=0)
        recorded = self._recorded_quote_validity(bid)
        if recorded is None:
            return {'status': 'sin_vigencia_registrada'}
        return validity_status(dict(recorded), as_of, warning_days)

    def expiring_quotes(self, as_of, warning_days):
        self.guard_commercial()
        as_of = date.fromisoformat(iso_date(as_of))
        warning_days = validated_days(warning_days, minimum=0)
        horizon = as_of + timedelta(days=min(warning_days, (date.max - as_of).days))
        rows = self.rows(
            'SELECT b.id,b.code,b.project,b.client,v.days,v.valid_from,v.valid_until,p.state AS project_state '
            'FROM budget_quote_validity v JOIN budgets b ON b.id=v.budget_id '
            'LEFT JOIN projects p ON p.budget_id=b.id '
            'WHERE v.valid_from<=? AND v.valid_until BETWEEN ? AND ? AND b.status=\'Emitido\' '
            'ORDER BY v.valid_until,b.id', (as_of.isoformat(), as_of.isoformat(), horizon.isoformat()),
        )
        return [validity_status(row, as_of, warning_days) for row in rows]

    def customer_document(self,bid):
        self.guard()
        b=self.budget(bid)
        if b['status']!='Emitido':raise ValueError('Emite el presupuesto antes de generar el documento del cliente.')
        client=json.loads(b['client_snapshot'])
        stored_lines = self.lines(bid)
        document = {'code':b['code'],'date':b['date'],'project':b['project'],'client':client.get('name',b['client']),
          'tax_id':client.get('tax_id',''),'email':client.get('email',''),'phone':client.get('phone',''),'address':client.get('address',''),
          'issued_at':b['issued_at'],'total':str(self.total(bid)),
          'company':client.get('_issuer',{'name':'SEFEL Ingeniería & Construcción'}),
          'lines':[{key:r[key] for key in ('code','name','unit','quantity','unit_price','subtotal')} for r in stored_lines]}
        if b['sale_pricing_snapshot'] is not None:
            pricing = json.loads(b['sale_pricing_snapshot'])
            document['sale_pricing'] = pricing
            if pricing.get('calculation_version') == 'classified-v1':
                sources = [{'quantity': row['quantity'], 'components': json.loads(row['breakdown'])} for row in stored_lines]
                for line, net in zip(document['lines'], classified_document_lines(sources, pricing)):
                    line.update(net)
                document['total'] = pricing['direct_cost']
        validity = self._recorded_quote_validity(bid)
        if validity is not None:
            document['validity'] = dict(validity)
        return document

    def document_bytes(self,bid,content=None):
        self.guard()
        if self.budget(bid)['status']!='Emitido':raise ValueError('Emite el presupuesto antes de generar su documento.')
        with self.db:
            if content is not None:
                if not valid_customer_pdf(content):raise ValueError('Documento PDF inválido.')
                self.db.execute('INSERT OR IGNORE INTO customer_documents VALUES(?,?,?,?)',
                    (bid,content,hashlib.sha256(content).hexdigest(),now()))
                self.event('generar / recuperar PDF de cliente',detail=bid)
            return self._read_customer_pdf(bid)

    def _read_customer_pdf(self, bid):
        row = self.db.execute(f'SELECT {BOUNDED_PDF_CONTENT},d.sha256 FROM customer_documents d WHERE d.budget_id=?',
                              (bid,)).fetchone()
        if row is None:
            return None
        if not matches_customer_pdf_hash(row['content'], row['sha256']):
            raise ValueError('El PDF almacenado no supera la verificación de integridad.')
        return row['content']

    def projects(self):
        self.guard()
        query = "SELECT p.*,COALESCE(b.code,'') AS code,COALESCE(NULLIF(p.project_name,''),b.project) AS project,COALESCE(NULLIF(p.project_client,''),b.client,'') AS client FROM projects p LEFT JOIN budgets b ON b.id=p.budget_id"
        args = ()
        if self.role() == 'Jefe de Terreno':
            query += ' JOIN project_assignments a ON a.project_id=p.id WHERE a.account=?'
            args = (self.actor,)
        rows = self.rows(query + ' ORDER BY p.id DESC', args)
        for row in rows:row['project_code']=f"OBR-{row['id']:06d}"
        return rows

    def create_project(self, name, client_id=None):
        self.guard_commercial()
        name = required(name, 'Proyecto')
        client, _ = self._budget_client('', client_id)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            project_id = self.db.execute(
                "INSERT INTO projects(budget_id,state,updated_at,project_name,project_client,project_client_id) "
                "VALUES(NULL,'Sin presupuesto',?,?,?,?)", (now(), name, client, client_id),
            ).lastrowid
            self.event('crear proyecto', detail=project_id)
        return project_id

    def project_budget_links(self, pid):
        self.cost_project(pid)
        return self.rows('SELECT b.id,b.code,b.project,b.status FROM project_budget_links l '
                         'JOIN budgets b ON b.id=l.budget_id WHERE l.project_id=? ORDER BY b.id DESC', (pid,))

    def project_budget_items(self, pid, bid):
        if type(pid) is not int or not 1 <= pid < 2**63:
            raise ValueError('Proyecto inválido.')
        project = self.cost_project(pid)
        if type(bid) is not int or not 1 <= bid < 2**63:
            raise ValueError('Presupuesto inválido.')
        budget = self.db.execute('''SELECT b.id,b.code,b.project,b.status FROM budgets b
            WHERE b.id=? AND b.status='Emitido' AND (b.id=? OR EXISTS (
                SELECT 1 FROM project_budget_links l WHERE l.project_id=? AND l.budget_id=b.id))''',
                                 (bid, project['budget_id'], pid)).fetchone()
        if budget is None:
            raise PermissionError('Presupuesto no disponible para este proyecto.')
        return {**dict(budget), 'lines': self.rows(
            'SELECT id AS line_id,code,name,unit,quantity FROM budget_lines WHERE budget_id=? ORDER BY id',
            (bid,),
        )}

    def budget_project(self, bid):
        self.guard()
        if type(bid) is not int or bid <= 0:
            raise ValueError('Presupuesto inválido.')
        rows = self.db.execute('SELECT id AS project_id FROM projects WHERE budget_id=? '
                               'UNION SELECT project_id FROM project_budget_links WHERE budget_id=?',
                               (bid, bid)).fetchall()
        if not rows:
            return None
        if len(rows) != 1:
            raise ValueError('El presupuesto tiene asociaciones inconsistentes.')
        pid = rows[0]['project_id']
        try:
            self.cost_project(pid)
        except PermissionError:
            return None
        return {'id': pid, 'project_code': f'OBR-{pid:06d}'}
    def assign_project_budget(self, pid, bid):
        self.guard_commercial()
        if type(pid) is not int or type(bid) is not int or pid <= 0 or bid <= 0:
            raise ValueError('Proyecto o presupuesto inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            suffix = '' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE'
            budget = self.db.execute('SELECT id FROM budgets WHERE id=?' + suffix, (bid,)).fetchone()
            project = self.db.execute('SELECT * FROM projects WHERE id=?' + suffix, (pid,)).fetchone()
            if not budget or not project:
                raise ValueError('Proyecto o presupuesto no encontrado.')
            if project['budget_id'] == bid:
                return {'assigned': True}
            if project['budget_id'] is not None or project['state'] != 'Sin presupuesto':
                raise ValueError('El proyecto ya tiene presupuesto base.')
            if self.db.execute('SELECT id FROM projects WHERE budget_id=?', (bid,)).fetchone() or self.db.execute('SELECT project_id FROM project_budget_links WHERE budget_id=?', (bid,)).fetchone():
                raise ValueError('El presupuesto ya pertenece a un proyecto.')
            root = self._budget_family_root(bid)
            if self.db.execute(
                'SELECT 1 FROM projects p LEFT JOIN budget_revisions r ON r.budget_id=p.budget_id '
                'WHERE p.budget_id=? OR r.root_id=? LIMIT 1', (root, root),
            ).fetchone() or self.db.execute(
                'SELECT 1 FROM project_budget_links l LEFT JOIN budget_revisions r ON r.budget_id=l.budget_id '
                'WHERE l.budget_id=? OR r.root_id=? LIMIT 1', (root, root),
            ).fetchone():
                raise ValueError('Otro documento de esta familia ya pertenece a un proyecto.')
            self.db.execute("UPDATE projects SET budget_id=?,state='En elaboración',updated_at=? WHERE id=?", (bid, now(), pid))
            self.event('asignar presupuesto base', detail=f'{pid}: {bid}')
        return {'assigned': True}

    def link_project_budget(self, pid, bid):
        self.guard_commercial()
        if type(pid) is not int or type(bid) is not int or pid <= 0 or bid <= 0:
            raise ValueError('Proyecto o presupuesto inválido.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            lock_sql = 'SELECT id FROM budgets WHERE id=?' + ('' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE')
            if not self.db.execute(lock_sql, (bid,)).fetchone():
                raise ValueError('Presupuesto no encontrado.')
            project = self.cost_project(pid)
            if project['state'] == PROJECT_STATES[-1]:
                raise ValueError('El proyecto finalizado es de solo lectura.')
            if project['budget_id'] is None:
                raise ValueError('Asigna primero un presupuesto base al proyecto.')
            if self.db.execute('SELECT id FROM projects WHERE budget_id=?', (bid,)).fetchone():
                raise ValueError('El presupuesto ya es presupuesto base de un proyecto.')
            existing = self.db.execute('SELECT project_id FROM project_budget_links WHERE budget_id=?', (bid,)).fetchone()
            if existing:
                if existing['project_id'] == pid:
                    return {'linked': True, 'financial_effect': False}
                raise ValueError('El presupuesto ya está asociado a otro proyecto.')
            root = self._budget_family_root(bid)
            if self.db.execute(
                'SELECT 1 FROM projects p LEFT JOIN budget_revisions r ON r.budget_id=p.budget_id '
                'WHERE (p.budget_id=? OR r.root_id=?) AND p.id<>? LIMIT 1', (root, root, pid),
            ).fetchone() or self.db.execute(
                'SELECT 1 FROM project_budget_links l LEFT JOIN budget_revisions r ON r.budget_id=l.budget_id '
                'WHERE (l.budget_id=? OR r.root_id=?) AND l.project_id<>? LIMIT 1', (root, root, pid),
            ).fetchone():
                raise ValueError('Otro presupuesto de esta familia pertenece a un proyecto diferente.')
            self.db.execute('INSERT INTO project_budget_links(project_id,budget_id) VALUES(?,?)', (pid,bid))
            self.event('asociar presupuesto adicional', detail=f'{pid}: {bid}')
        return {'linked': True, 'financial_effect': False}

    def mark_sent(self,bid):
        self.guard_commercial()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            lock_sql = 'SELECT id FROM budgets WHERE id=?' + ('' if isinstance(self.db, sqlite3.Connection) else ' FOR UPDATE')
            self.db.execute(lock_sql, (bid,)).fetchone()
            if self.db.execute('SELECT 1 FROM project_budget_links WHERE budget_id=?', (bid,)).fetchone():
                raise ValueError('El presupuesto ya está asociado a un proyecto existente.')
            if self.budget(bid)['status']!='Emitido':raise ValueError('Solo puedes registrar el envío de un presupuesto emitido.')
            if self._read_customer_pdf(bid) is None:
                raise ValueError('Genera primero el PDF del cliente.')
            root = self._budget_family_root(bid)
            linked = self.db.execute(
                'SELECT 1 FROM projects p LEFT JOIN budget_revisions r ON r.budget_id=p.budget_id '
                'WHERE (p.budget_id=? OR r.root_id=?) AND p.budget_id<>? LIMIT 1', (root, root, bid),
            ).fetchone()
            additional_family = self.db.execute(
                'SELECT 1 FROM project_budget_links l LEFT JOIN budget_revisions r ON r.budget_id=l.budget_id '
                'WHERE (l.budget_id=? OR r.root_id=?) AND NOT EXISTS ('
                'SELECT 1 FROM projects p WHERE p.id=l.project_id AND p.budget_id=?) LIMIT 1',
                (root, root, bid),
            ).fetchone()
            if linked or additional_family:
                raise ValueError('Ya existe un proyecto para otro documento de esta familia de presupuestos.')
            existing_project = self.db.execute('SELECT id,state FROM projects WHERE budget_id=?', (bid,)).fetchone()
            if existing_project:
                if existing_project['state'] == 'En elaboración':
                    self.db.execute("UPDATE projects SET state='Enviado a cliente',updated_at=? WHERE id=?", (now(), existing_project['id']))
                    self.event('registrar envío a cliente', detail=bid)
                return
            self.db.execute('INSERT INTO projects(budget_id,state,updated_at) VALUES(?,?,?)',(bid,PROJECT_STATES[0],now()))
            self.event('registrar envío a cliente',detail=bid)

    def advance_project(self,pid,new_state,reason=None):
        self.guard_commercial()
        if not self.is_installation_owner(self.actor):
            raise PermissionError('Solo el administrador principal puede cambiar el estado de un proyecto.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row=self.db.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if not row:raise ValueError('Proyecto no encontrado.')
            if row['state'] not in PROJECT_STATES:raise ValueError('Primero emite y registra el envío del presupuesto base.')
            current=PROJECT_STATES.index(row['state'])
            forward = current < len(PROJECT_STATES)-1 and new_state == PROJECT_STATES[current+1]
            backward = current > 0 and new_state == PROJECT_STATES[current-1]
            if not (forward or backward):raise ValueError('Selecciona el estado inmediatamente anterior o siguiente.')
            if backward and (not isinstance(reason,str) or not 3 <= len(reason.strip()) <= 500):
                raise ValueError('Indica el motivo de la reversión (entre 3 y 500 caracteres).')
            if new_state == PROJECT_STATES[-1] and self.db.execute(
                "SELECT 1 FROM expense_reviews r JOIN project_expenses e ON e.id=r.expense_id "
                "WHERE e.project_id=? AND r.status='pendiente' AND e.void_reason IS NULL LIMIT 1", (pid,),
            ).fetchone():
                raise ValueError('Resuelve los gastos pendientes antes de finalizar el proyecto.')
            self.db.execute('UPDATE projects SET state=?,updated_at=? WHERE id=?',(new_state,now(),pid))
            self.event('cambiar estado de proyecto',detail=f'{pid}: {row["state"]} -> {new_state}' + (f'; motivo: {reason.strip()}' if backward else ''))

    def cost_project(self,pid,write=False):
        self.guard()
        if self.role() == 'Jefe de Terreno' and not self.db.execute(
            'SELECT 1 FROM project_assignments WHERE project_id=? AND account=?', (pid, self.actor),
        ).fetchone():
            raise PermissionError('Proyecto no disponible para esta cuenta.')
        row=self.db.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
        if not row:raise ValueError('Proyecto no encontrado.')
        if write and row['state']==PROJECT_STATES[-1]:raise ValueError('El proyecto finalizado es de solo lectura.')
        if write and row['state'] in ('Sin presupuesto', 'En elaboración'):
            raise ValueError('Primero emite y registra el envío del presupuesto base.')
        return row

    def project_progress(self, pid):
        from project_progress import weighted_progress
        project = self.cost_project(pid)
        rows = self.rows(
            'SELECT l.id AS line_id,l.code,l.name,l.unit,l.quantity,l.unit_price,'
            'e.id AS entry_id,e.progress,e.observation,e.created_at FROM budget_lines l '
            'LEFT JOIN project_progress_entries e ON e.id=('
            'SELECT MAX(h.id) FROM project_progress_entries h WHERE h.project_id=? AND h.budget_line_id=l.id) '
            'WHERE l.budget_id=? ORDER BY l.id', (pid, project['budget_id']))
        overall = weighted_progress(rows)
        public = [{key: (Decimal(row[key]) if key == 'progress' and row[key] is not None else row[key])
                   for key in ('line_id', 'entry_id', 'code', 'name', 'unit', 'progress', 'observation', 'created_at')}
                  for row in rows]
        return {'overall': overall, 'lines': public}

    def project_progress_history(self, pid, before_id=None, limit=50):
        project = self.cost_project(pid)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('El tamaño de página debe estar entre 1 y 100.')
        if before_id is not None and (type(before_id) is not int or not 1 <= before_id < 2**63):
            raise ValueError('El cursor de avance es inválido.')
        query = ('SELECT e.id,e.budget_line_id,l.code,l.name,e.progress,e.observation,e.created_at '
                 'FROM project_progress_entries e JOIN budget_lines l ON l.id=e.budget_line_id '
                 'WHERE e.project_id=? AND l.budget_id=?')
        args = [pid, project['budget_id']]
        if before_id is not None:
            query += ' AND e.id<?'
            args.append(before_id)
        rows = self.rows(query + ' ORDER BY e.id DESC LIMIT ?', (*args, limit))
        for row in rows:
            row['progress'] = Decimal(row['progress'])
        return rows

    def add_project_progress(self, pid, line_id, value, observation=''):
        if type(line_id) is not int or line_id <= 0:
            raise ValueError('Partida inválida.')
        progress = amount(value, scale=4)
        if progress > 100:
            raise ValueError('El avance debe estar entre 0 y 100.')
        if not isinstance(observation, str):
            raise ValueError('Observación inválida.')
        observation = normalize_observation(observation) if observation.strip() else ''
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            project = self.cost_project(pid, write=True)
            if not self.db.execute('SELECT 1 FROM budget_lines WHERE id=? AND budget_id=?',
                                   (line_id, project['budget_id'])).fetchone():
                raise ValueError('La partida no pertenece al proyecto.')
            entry = self.db.execute(
                'INSERT INTO project_progress_entries(project_id,budget_line_id,account,created_at,progress,observation) '
                'VALUES(?,?,?,?,?,?)', (pid, line_id, self.actor, now(), decimal_text(progress), observation),
            ).lastrowid
            self.event('registrar avance físico', detail=f'{pid}: {entry}')
        return entry

    def project_log(self, pid, before_id=None, limit=50):
        self.cost_project(pid)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('El tamaño de página debe estar entre 1 y 100.')
        if before_id is not None and (type(before_id) is not int or not 1 <= before_id < 2**63):
            raise ValueError('El cursor de la bitácora es inválido.')
        query = 'SELECT id,project_id,author,created_at,body FROM project_log_entries WHERE project_id=?'
        args = [pid]
        if before_id is not None:
            query += ' AND id<?'
            args.append(before_id)
        return self.rows(query + ' ORDER BY id DESC LIMIT ?', (*args, limit))

    def add_project_log_entry(self, pid, body):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.cost_project(pid, write=True)
            body = normalize_observation(body)
            worker = self.db.execute('SELECT first_name,last_name FROM worker_enrollment WHERE account=?',
                                     (self.actor,)).fetchone()
            name = ' '.join(part for part in (worker['first_name'], worker['last_name']) if part) if worker else ''
            author = name or self.actor
            entry = self.db.execute(
                'INSERT INTO project_log_entries(project_id,author,created_at,body,author_account) VALUES(?,?,?,?,?)',
                (pid, author, now(), body, self.actor),
            ).lastrowid
            self.event('agregar observación de proyecto', detail=f'{pid}: {entry}')
        return entry

    def cost_summary(self, pid):
        project = self.cost_project(pid)
        return self._cost_summary_rows(
            self._budget_lines(project['budget_id']),
            self.rows('SELECT * FROM project_allocations WHERE project_id=?', (pid,)),
            self._expense_rows((pid,)), self._commitments_for_projects((pid,)),
        )

    @staticmethod
    def _cost_summary_rows(lines, allocations, expenses, commitments):
        planned={category:Decimal(0) for category in CATEGORIES}
        # Use the issued APU snapshots, never current master prices.
        for line in lines:
            for component in json.loads(line['breakdown']):
                category = component['category']
                planned[category] = decimal_sum((planned[category], decimal_product(component['partial'], line['quantity'])))
        for row in allocations:
            planned[row['category']]=Decimal(row['amount'])
        spent={category:Decimal(0) for category in CATEGORIES}
        for row in expenses:
            if row['review_status'] in ('registrado', 'aprobado'):
                category = row['category']
                spent[category] = decimal_sum((spent[category], row['amount']))
        committed={c:Decimal(0) for c in CATEGORIES}
        for row in commitments:
            category = row['category']
            committed[category] = decimal_sum((committed[category], row['outstanding']))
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
        """Sum exact financials for authorized approved and executing projects."""
        self.guard()
        active_ids = tuple(project['id'] for project in self.projects() if project['state'] in PROJECT_STATES[1:3])
        totals = dict.fromkeys(('planned', 'actual', 'committed', 'balance', 'available'), Decimal('0.00'))

        def by_project(rows):
            groups = defaultdict(list)
            for row in rows:
                groups[row['project_id']].append(row)
            return groups

        # Keep bind counts bounded on both engines and preserve per-project rounding.
        for offset in range(0, len(active_ids), 200):
            project_ids = active_ids[offset:offset+200]
            placeholders = ','.join('?' for _ in project_ids)
            lines = by_project(self.rows(
                'SELECT p.id AS project_id,l.breakdown,l.quantity FROM projects p '
                f'JOIN budget_lines l ON l.budget_id=p.budget_id WHERE p.id IN ({placeholders}) ORDER BY l.id',
                project_ids,
            ))
            allocations = by_project(self.rows(
                f'SELECT * FROM project_allocations WHERE project_id IN ({placeholders})', project_ids,
            ))
            expenses = by_project(self._expense_rows(project_ids))
            commitments = by_project(self._commitments_for_projects(project_ids))
            for pid in project_ids:
                rows = self._cost_summary_rows(lines[pid], allocations[pid], expenses[pid], commitments[pid])
                for key in totals:
                    totals[key] = decimal_sum((totals[key], *(row[key] for row in rows)))
        return {'active_projects': len(active_ids), 'has_recorded_expenses': totals['actual'] > 0, **totals}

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
        return self._expense_rows((pid,))

    def _expense_rows(self, project_ids):
        placeholders = ','.join('?' for _ in project_ids)
        return self.rows(
            "SELECT e.*, CASE WHEN e.void_reason IS NOT NULL THEN 'anulado' "
            "ELSE COALESCE(r.status,'registrado') END AS review_status, "
            'r.reviewed_by,r.reviewed_at,r.reason AS review_reason,l.commitment_id '
            'FROM project_expenses e LEFT JOIN expense_reviews r ON r.expense_id=e.id '
            'LEFT JOIN expense_commitments l ON l.expense_id=e.id '
            f'WHERE e.project_id IN ({placeholders}) ORDER BY e.date DESC,e.id DESC', project_ids,
        )

    def _validate_expense_commitment(self, pid, commitment_id, category, value):
        if commitment_id is None:
            return
        commitment = next((row for row in self.commitments(pid) if row['id'] == commitment_id), None)
        if not commitment or commitment['closed_reason'] is not None or commitment['category'] != category:
            raise ValueError('Selecciona un compromiso abierto de la misma categoría y proyecto.')
        if value > commitment['outstanding']:
            raise ValueError('El pago supera el compromiso pendiente. Registra el exceso como gasto sin compromiso.')

    def _expense_for_review(self, pid, eid):
        row = self.db.execute(
            'SELECT e.account,e.amount,e.category,e.void_reason,r.status,l.commitment_id '
            'FROM project_expenses e LEFT JOIN expense_reviews r ON r.expense_id=e.id '
            'LEFT JOIN expense_commitments l ON l.expense_id=e.id WHERE e.id=? AND e.project_id=?', (eid, pid),
        ).fetchone()
        if row is None:
            raise ValueError('Gasto no disponible en este proyecto.')
        return row

    def add_expense(self,pid,category,date,description,value,reference='',commitment_id=None):
        return self._create_expense(pid, category, date, description, value, reference, commitment_id)

    def add_expense_once(self, key, pid, category, date, description, value, reference='', commitment_id=None):
        from financial_idempotency import financial_key

        self.guard()
        if commitment_id is not None and (type(commitment_id) is not int or not 1 <= commitment_id < 2**63):
            raise ValueError('Compromiso inválido.')
        return self._create_expense(pid, category, date, description, value, reference, commitment_id,
                                    key_hash=financial_key(key))

    def _create_expense(self, pid, category, date, description, value, reference, commitment_id, *, key_hash=None):
        from financial_idempotency import execute_financial_write

        self.guard()
        if category not in CATEGORIES:raise ValueError('Categoría inválida.')
        description=required(description,'Detalle',250)
        reference=str(reference).strip()
        if len(reference)>180 or any(ord(c)<32 for c in reference):raise ValueError('Referencia inválida.')
        date=iso_date(date)
        value=rounded(amount(value,positive=True))
        if value<=0:raise ValueError('El gasto debe ser de al menos $0,01.')

        def insert(project):
            self._validate_expense_commitment(pid, commitment_id, category, value)
            if project['state']==PROJECT_STATES[0]:raise ValueError('Aprueba el proyecto antes de registrar gastos reales.')
            eid=self.db.execute('''INSERT INTO project_expenses(project_id,category,date,description,reference,amount,account,created_at)
              VALUES(?,?,?,?,?,?,?,?)''',(pid,category,date,description,reference,str(value),self.actor,now())).lastrowid
            if commitment_id is not None:self.db.execute('INSERT INTO expense_commitments VALUES(?,?)',(eid,commitment_id))
            if self.role() == 'Jefe de Terreno':
                self.db.execute("INSERT INTO expense_reviews(expense_id,status) VALUES(?,'pendiente')", (eid,))
                self.event('registrar gasto pendiente', detail=f'{pid}: {eid}: {value}')
            else:
                self.event('registrar costo real',detail=f'{pid}: {eid}: {value}')
            return eid

        return execute_financial_write(self, pid, 'add_expense',
                                       (category, date, description, str(value), reference, commitment_id), key_hash, insert)

    def review_expense(self, pid, eid, decision, reason=''):
        self.guard_commercial()
        if decision not in ('aprobado', 'rechazado'):
            raise ValueError('Selecciona aprobar o rechazar el gasto.')
        if decision == 'rechazado' or reason != '':
            reason = required(reason, 'Motivo de revisión', 250)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.cost_project(pid, write=True)
            expense = self._expense_for_review(pid, eid)
            if expense['status'] != 'pendiente' or expense['void_reason'] is not None:
                raise ValueError('El gasto ya no está pendiente de revisión.')
            if expense['account'] == self.actor:
                raise PermissionError('La revisión requiere una cuenta distinta de quien registró el gasto.')
            if decision == 'aprobado':
                self._validate_expense_commitment(pid, expense['commitment_id'], expense['category'],
                                                  Decimal(expense['amount']))
            reviewed_at = now()
            changed = self.db.execute(
                "UPDATE expense_reviews SET status=?,reviewed_by=?,reviewed_at=?,reason=? "
                "WHERE expense_id=? AND status='pendiente'", (decision, self.actor, reviewed_at, reason, eid),
            ).rowcount
            if changed != 1:
                raise ValueError('El gasto ya no está pendiente de revisión.')
            self.event('revisar gasto de terreno', detail=f'{pid}: {eid}: {decision}')
        return {'id': eid, 'review_status': decision, 'reviewed_by': self.actor,
                'reviewed_at': reviewed_at, 'review_reason': reason}

    def void_expense(self,pid,eid,reason):
        self.guard();reason=required(reason,'Motivo',250)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE');self.cost_project(pid,write=True)
            expense = self._expense_for_review(pid, eid)
            if self.role() == 'Jefe de Terreno' and (expense['account'] != self.actor or expense['status'] != 'pendiente'):
                raise PermissionError('Solo puedes retirar tus propios gastos pendientes.')
            if expense['status'] == 'rechazado':
                raise ValueError('Un gasto rechazado conserva su revisión.')
            changed=self.db.execute('UPDATE project_expenses SET void_reason=?,voided_at=? WHERE id=? AND project_id=? AND void_reason IS NULL',
                                    (reason,now(),eid,pid)).rowcount
            if not changed:raise ValueError('El gasto no existe en este proyecto o ya fue anulado.')
            self.event('retirar gasto pendiente' if expense['status'] == 'pendiente' else 'anular costo real',
                       detail=f'{pid}: {eid}: {reason}')

    def _attachment_scope(self, pid, scope, owner_id, *, write=False):
        if type(pid) is not int or not 1 <= pid < 2**63 or type(owner_id) is not int or not 1 <= owner_id < 2**63:
            raise ValueError('Proyecto o registro de adjunto inválido.')
        self.cost_project(pid, write=write)
        if scope is EXPENSE_RECEIPTS:
            expense = self.db.execute('SELECT voided_at FROM project_expenses WHERE id=? AND project_id=?',
                                      (owner_id, pid)).fetchone()
            if expense is None:
                raise ValueError('Gasto no disponible en este proyecto.')
            if write and expense['voided_at'] is not None:
                raise ValueError('El gasto anulado es de solo lectura.')

    def expense_receipts(self, pid, expense_id):
        return self._attachments(pid, EXPENSE_RECEIPTS, expense_id)

    def expense_receipt(self, pid, expense_id, receipt_id):
        return self._attachment(pid, EXPENSE_RECEIPTS, expense_id, receipt_id)

    def add_expense_receipt(self, pid, expense_id, file_name, content):
        return self._add_attachment(pid, EXPENSE_RECEIPTS, expense_id, file_name, content)

    def project_documents(self, pid):
        return self._attachments(pid, PROJECT_DOCUMENTS, pid)

    def project_document(self, pid, document_id):
        return self._attachment(pid, PROJECT_DOCUMENTS, pid, document_id)

    def add_project_document(self, pid, file_name, content):
        return self._add_attachment(pid, PROJECT_DOCUMENTS, pid, file_name, content)

    def _attachments(self, pid, scope, owner_id):
        self._attachment_scope(pid, scope, owner_id)
        return self.rows(
            f'SELECT id,{scope.scope_key},file_name,media_type,size_bytes,sha256,uploader,created_at '
            f'FROM {scope.table} WHERE {scope.scope_key}=? ORDER BY id DESC', (owner_id,),
        )

    def _attachment(self, pid, scope, owner_id, attachment_id):
        self._attachment_scope(pid, scope, owner_id)
        if type(attachment_id) is not int or not 1 <= attachment_id < 2**63:
            raise ValueError('Adjunto inválido.')
        row = self.db.execute(f'SELECT * FROM {scope.table} WHERE id=? AND {scope.scope_key}=?',
                              (attachment_id, owner_id)).fetchone()
        if row is None:
            raise ValueError('Adjunto no disponible para este registro.')
        attachment = dict(row)
        metadata = tuple(attachment[key] for key in ('file_name', 'media_type', 'size_bytes', 'sha256'))
        attachment['content'] = verify_stored_attachment(
            self.db, scope.chunks_table, scope.chunk_key, attachment_id, metadata, collect=True,
        )
        return attachment

    def _add_attachment(self, pid, scope, owner_id, file_name, content):
        from receipts import RECEIPT_CHUNK_BYTES, validate_receipt

        self._attachment_scope(pid, scope, owner_id, write=True)
        file_name, media_type = validate_receipt(file_name, content)
        digest = hashlib.sha256(content).hexdigest()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._attachment_scope(pid, scope, owner_id, write=True)
            existing = self.db.execute(f'SELECT id FROM {scope.table} WHERE {scope.scope_key}=? AND sha256=?',
                                       (owner_id, digest)).fetchone()
            if existing is not None:
                self._attachment(pid, scope, owner_id, existing['id'])
                return existing['id']
            attachment_id = self.db.execute(
                f'INSERT INTO {scope.table}({scope.scope_key},file_name,media_type,size_bytes,sha256,uploader,created_at) '
                'VALUES(?,?,?,?,?,?,?)',
                (owner_id, file_name, media_type, len(content), digest, self.actor, now()),
            ).lastrowid
            for number, offset in enumerate(range(0, len(content), RECEIPT_CHUNK_BYTES)):
                self.db.execute(f'INSERT INTO {scope.chunks_table}({scope.chunk_key},part_number,content) VALUES(?,?,?)',
                                (attachment_id, number, content[offset:offset + RECEIPT_CHUNK_BYTES]))
            event = 'adjuntar comprobante' if scope is EXPENSE_RECEIPTS else 'adjuntar documento de proyecto'
            self.event(event, detail=f'{pid}: {owner_id}: {attachment_id}')
        return attachment_id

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
