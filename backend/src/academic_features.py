from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby

from business_rules import catalog_unit_key, code_value, decimal_product, decimal_sum, decimal_text


TABLES = {
    'apu_catalog': '''CREATE TABLE IF NOT EXISTS apu_catalog(
      id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
      unit TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)))''',
    'apu_components': '''CREATE TABLE IF NOT EXISTS apu_components(
      apu_id INTEGER NOT NULL REFERENCES apu_catalog(id),
      resource_id INTEGER NOT NULL REFERENCES resources(id),
      consumption TEXT NOT NULL CHECK(CAST(consumption AS REAL)>0),
      PRIMARY KEY(apu_id,resource_id))''',
    'item_apus': '''CREATE TABLE IF NOT EXISTS item_apus(
      item_id INTEGER NOT NULL REFERENCES items(id),
      apu_id INTEGER NOT NULL REFERENCES apu_catalog(id),
      factor TEXT NOT NULL CHECK(CAST(factor AS REAL)>0), PRIMARY KEY(item_id,apu_id))''',
    'issued_totals': '''CREATE TABLE IF NOT EXISTS issued_totals(
      line_id INTEGER PRIMARY KEY REFERENCES budget_lines(id), subtotal TEXT NOT NULL)''',
    'project_commitments': '''CREATE TABLE IF NOT EXISTS project_commitments(
      id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
      category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
      description TEXT NOT NULL, amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>0),
      account TEXT NOT NULL, created_at TEXT NOT NULL, closed_reason TEXT, closed_at TEXT)''',
    'expense_commitments': '''CREATE TABLE IF NOT EXISTS expense_commitments(
      expense_id INTEGER PRIMARY KEY REFERENCES project_expenses(id),
      commitment_id INTEGER NOT NULL REFERENCES project_commitments(id))''',
}


class AcademicFeatures:
    def migrate_academic(self):
        if self.db.execute('PRAGMA user_version').fetchone()[0] >= 6:
            return
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            for statement in TABLES.values():
                self.db.execute(statement)
            self.db.execute("INSERT INTO apu_catalog SELECT a.id,'APU-' || printf('%06d',a.id),i.name,i.unit,i.active FROM apus a JOIN items i ON i.id=a.item_id")
            self.db.execute('INSERT INTO apu_components SELECT * FROM components')
            self.db.execute("INSERT INTO item_apus SELECT item_id,id,'1' FROM apus")
            for row in self.db.execute("SELECT l.id,l.quantity,l.unit_price FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE b.status='Emitido'").fetchall():
                total = (Decimal(row['quantity']) * Decimal(row['unit_price'])).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
                self.db.execute('INSERT INTO issued_totals VALUES(?,?)', (row['id'], str(total)))
            for event in ('UPDATE','DELETE'):
                self.db.execute("CREATE TRIGGER frozen_totals_"+event.lower()+" BEFORE "+event+" ON issued_totals BEGIN SELECT RAISE(ABORT,'Total emitido inmutable'); END")
            self.db.execute("CREATE TRIGGER frozen_totals_insert BEFORE INSERT ON issued_totals WHEN (SELECT b.status FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE l.id=NEW.line_id)='Emitido' BEGIN SELECT RAISE(ABORT,'Total emitido inmutable'); END")
            self.db.execute('PRAGMA user_version=6')

    def generated_code(self, table, prefix, kind=None):
        query = 'SELECT code FROM ' + table
        args = ()
        if kind:
            query += ' WHERE kind=?'
            args = (kind,)
        codes = {row['code'].upper() for row in self.db.execute(query, args).fetchall()}
        numbers = [int(value[len(prefix)+1:]) for value in codes
                   if value.startswith(prefix+'-') and value[len(prefix)+1:].isdigit()]
        number = max(numbers, default=0) + 1
        while f'{prefix}-{number:06d}' in codes:
            number += 1
        return f'{prefix}-{number:06d}'

    def validated_code(self, value, table, prefix, identifier=None, kind=None):
        if value is None and identifier is None:
            value = ''
        if not isinstance(value,str):
            raise ValueError('Código: ingresa texto o deja el campo vacío para generar uno.')
        if identifier is None and value.strip() and getattr(self, 'automatic_creation_codes', False):
            raise ValueError('Deja el código vacío para generarlo automáticamente.')
        if not str(value).strip():
            if identifier is not None:
                raise ValueError('El código de un registro existente no puede quedar vacío.')
            return self.generated_code(table, prefix, kind)
        existing = None
        if identifier is not None:
            existing = self.db.execute('SELECT code FROM '+table+' WHERE id=?', (identifier,)).fetchone()
            if not existing:
                raise ValueError('El registro ya no existe. Actualiza el listado.')
        if existing and value == existing['code']:
            return value
        if existing and getattr(self, 'automatic_creation_codes', False):
            raise ValueError('Conserva el código existente al editar el registro.')
        result = code_value(value)
        query = 'SELECT id FROM '+table+' WHERE upper(code)=?'
        args = [result]
        if kind:
            query += ' AND kind=?'
            args.append(kind)
        duplicate = self.db.execute(query, args).fetchone()
        if duplicate and duplicate['id'] != identifier:
            raise ValueError('Código duplicado. Usa otro código o deja vacío para generar uno nuevo.')
        return result

    def apus(self):
        self.guard()
        return self.rows('SELECT * FROM apu_catalog ORDER BY code')

    def _insert_apu(self, code, name, unit, active=True):
        return self.db.execute('INSERT INTO apu_catalog(code,name,unit,active) VALUES(?,?,?,?)',
                               (code, name, unit, int(active))).lastrowid

    def save_apu(self, code, name, unit, active=True, aid=None):
        from core import required
        self.guard('catalog')
        name, unit = required(name, 'Nombre del APU'), required(unit, 'Unidad', 20)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            code = self.validated_code(code, 'apu_catalog', 'APU', aid)
            if aid is None:
                aid = self._insert_apu(code, name, unit, active)
            else:
                linked = self.db.execute('SELECT COUNT(*) AS n FROM item_apus WHERE apu_id=?', (aid,)).fetchone()['n']
                old = self.db.execute('SELECT unit FROM apu_catalog WHERE id=?', (aid,)).fetchone()
                if linked and old['unit'] != unit:
                    raise ValueError('Desasocia el APU de sus partidas antes de cambiar su unidad.')
                self.db.execute('UPDATE apu_catalog SET code=?,name=?,unit=?,active=? WHERE id=?', (code,name,unit,int(active),aid))
            self.event('guardar APU', detail=aid)
        return aid

    def item_apus(self, iid):
        self.guard()
        return self.rows('SELECT a.*,l.factor FROM item_apus l JOIN apu_catalog a ON a.id=l.apu_id WHERE l.item_id=? ORDER BY a.code', (iid,))

    def apu_items(self, aid):
        self.guard()
        return self.rows('SELECT i.*,l.factor FROM item_apus l JOIN items i ON i.id=l.item_id WHERE l.apu_id=? ORDER BY i.code', (aid,))

    def link_apu(self, iid, aid, factor='1'):
        from core import amount
        self.guard('catalog')
        factor = str(amount(factor, positive=True, scale=6))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            item = self.db.execute('SELECT * FROM items WHERE id=?', (iid,)).fetchone()
            apu = self.db.execute('SELECT * FROM apu_catalog WHERE id=?', (aid,)).fetchone()
            if not item or not apu or not item['active'] or not apu['active']:
                raise ValueError('Selecciona una partida y un APU activos.')
            if catalog_unit_key(item['unit']) != catalog_unit_key(apu['unit']):
                raise ValueError('La unidad del APU debe coincidir con la unidad de la partida.')
            self._write_item_apu(iid, aid, factor)
            self.event('asociar APU a partida', detail=f'{iid}: {aid}: {factor}')

    def _write_item_apu(self, iid, aid, factor):
        self.db.execute('INSERT INTO item_apus VALUES(?,?,?) ON CONFLICT(item_id,apu_id) DO UPDATE SET factor=excluded.factor',
                        (iid, aid, factor))

    def unlink_apu(self, iid, aid):
        self.guard('catalog')
        with self.db:
            self.db.execute('DELETE FROM item_apus WHERE item_id=? AND apu_id=?', (iid,aid))
            self.event('desasociar APU de partida', detail=f'{iid}: {aid}')

    def apu_breakdown(self, aid):
        self.guard()
        rows = self.rows('SELECT r.*,c.consumption FROM apu_components c JOIN resources r ON r.id=c.resource_id WHERE c.apu_id=? ORDER BY r.category,r.code', (aid,))
        for row in rows:
            row['partial'] = decimal_text(decimal_product(row['price'], row['consumption']))
        return rows

    def apu_template_cost(self, aid):
        return decimal_sum(row['partial'] for row in self.apu_breakdown(aid))

    def set_apu_component(self, aid, rid, consumption):
        from core import amount
        self.guard('catalog')
        consumption = str(amount(consumption, positive=True, scale=6))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            apu = self.db.execute('SELECT active FROM apu_catalog WHERE id=?', (aid,)).fetchone()
            resource = self.db.execute('SELECT active FROM resources WHERE id=?', (rid,)).fetchone()
            if not apu or not resource or not apu['active'] or not resource['active']:
                raise ValueError('Solo puedes modificar APU activos e incorporar recursos activos.')
            self._write_apu_component(aid, rid, consumption)
            self.event('guardar recurso de APU', detail=f'{aid}: {rid}')

    def _write_apu_component(self, aid, rid, consumption):
        self.db.execute('INSERT INTO apu_components VALUES(?,?,?) ON CONFLICT(apu_id,resource_id) DO UPDATE SET consumption=excluded.consumption',
                        (aid, rid, consumption))

    def remove_apu_component(self, aid, rid):
        self.guard('catalog')
        with self.db:
            self.db.execute('DELETE FROM apu_components WHERE apu_id=? AND resource_id=?', (aid,rid))
            self.event('quitar recurso de APU', detail=f'{aid}: {rid}')

    def commitments(self, pid):
        self.cost_project(pid)
        return self._commitments_for_projects((pid,))

    def _commitments_for_projects(self, project_ids):
        placeholders = ','.join('?' for _ in project_ids)
        rows = self.rows(f'SELECT * FROM project_commitments WHERE project_id IN ({placeholders}) ORDER BY id',
                         project_ids)
        if not rows:
            return rows
        with closing(self.db.execute(f"""
            SELECT l.commitment_id, e.amount
            FROM project_commitments c
            JOIN expense_commitments l ON l.commitment_id=c.id
            JOIN project_expenses e ON e.id=l.expense_id
            LEFT JOIN expense_reviews r ON r.expense_id=e.id
            WHERE c.project_id IN ({placeholders}) AND e.void_reason IS NULL
              AND (r.expense_id IS NULL OR r.status='aprobado')
            ORDER BY l.commitment_id
        """, project_ids)) as payments:
            totals = {
                commitment_id: decimal_sum(expense['amount'] for expense in group)
                for commitment_id, group in groupby(payments, key=lambda expense: expense['commitment_id'])
            }
        for row in rows:
            row['paid'] = totals.get(row['id'], Decimal(0))
            if row['closed_reason'] is None:
                remaining = decimal_sum((row['amount'], row['paid'].copy_negate()))
                row['outstanding'] = max(Decimal(0), remaining)
            else:
                row['outstanding'] = Decimal(0)
        return rows

    def add_commitment(self, pid, category, description, value):
        return self._create_commitment(pid, category, description, value)

    def add_commitment_once(self, key, pid, category, description, value):
        from financial_idempotency import financial_key

        self.guard()
        return self._create_commitment(pid, category, description, value, key_hash=financial_key(key))

    def _create_commitment(self, pid, category, description, value, *, key_hash=None):
        from core import CATEGORIES, amount, required, rounded, now
        from financial_idempotency import execute_financial_write

        self.guard()
        if category not in CATEGORIES:
            raise ValueError('Categoría inválida.')
        description = required(description, 'Detalle del compromiso', 250)
        value = rounded(amount(value, positive=True))
        if value <= 0:
            raise ValueError('El compromiso debe ser de al menos $0,01.')
        def insert(project):
            if project['state']=='Enviado a cliente':
                raise ValueError('Aprueba el proyecto antes de registrar compromisos.')
            cid = self.db.execute('INSERT INTO project_commitments(project_id,category,description,amount,account,created_at) VALUES(?,?,?,?,?,?)', (pid,category,description,str(value),self.actor,now())).lastrowid
            self.event('registrar compromiso', detail=f'{pid}: {cid}')
            return cid

        return execute_financial_write(self, pid, 'add_commitment', (category, description, str(value)), key_hash, insert)

    def close_commitment(self, pid, cid, reason):
        from core import required, now
        self.guard()
        reason = required(reason, 'Motivo de cierre', 250)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.cost_project(pid, write=True)
            changed = self.db.execute('UPDATE project_commitments SET closed_reason=?,closed_at=? WHERE id=? AND project_id=? AND closed_reason IS NULL', (reason,now(),cid,pid)).rowcount
            if not changed:
                raise ValueError('El compromiso no existe o ya está cerrado.')
            self.event('cerrar compromiso', detail=f'{pid}: {cid}: {reason}')
