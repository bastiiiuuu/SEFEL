import tempfile
import hashlib
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from core import Store
from project_draft_schema import upgrade_project_drafts


class ProjectDraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'db.sqlite'
        self.store = Store(self.path)
        with patch('core.ITERATIONS', 1000):
            self.store.create_admin('owner', 'test-password-2026')
        self.store.login('owner', 'test-password-2026')
        with self.store.db:self.store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'owner')")
        self.store.seed_demo()

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_create_assign_and_send(self):
        project = self.store.create_project('Habilitación de bodega')
        row = next(x for x in self.store.projects() if x['id'] == project)
        self.assertEqual((row['budget_id'], row['state'], row['project']),
                         (None, 'Sin presupuesto', 'Habilitación de bodega'))
        self.assertEqual(self.store.global_search('Habilitación')[0]['id'], project)
        with self.assertRaises(ValueError):
            self.store.add_expense(project, 'Material', '2026-12-01', 'Gasto', '100')
        bid = self.store.save_budget('B1', '2026-12-01', 'Presupuesto', 'Cliente')
        self.assertEqual(self.store.assign_project_budget(project, bid), {'assigned': True})
        self.assertEqual(self.store.assign_project_budget(project, bid), {'assigned': True})
        self.store.add_line(bid, self.store.items()[0]['id'], '2')
        self.store.issue(bid)
        self.store.document_bytes(bid, b'%PDF-test')
        self.store.mark_sent(bid)
        rows = self.store.projects()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['id'], rows[0]['state']), (project, 'Enviado a cliente'))
        self.assertEqual(self.store.document_bytes(bid), b'%PDF-test')

    def test_multiple_projects_can_start_without_budget(self):
        first = self.store.create_project('Obra uno')
        second = self.store.create_project('Obra dos')
        projects = [p for p in self.store.projects() if p['id'] in (first, second)]
        self.assertEqual(len(projects), 2)
        self.assertTrue(all(p['budget_id'] is None and p['state'] == 'Sin presupuesto' for p in projects))

    def test_financial_writes_require_issued_budget_and_recorded_send(self):
        project = self.store.create_project('Proyecto pendiente')
        bid = self.store.save_budget('DRAFT', '2026-12-01', 'Proyecto pendiente', 'Cliente')
        self.store.assign_project_budget(project, bid)
        for operation in (
            lambda: self.store.add_expense(project, 'Material', '2026-12-01', 'Gasto', '100'),
            lambda: self.store.add_commitment(project, 'Material', 'Suministro', '100'),
            lambda: self.store.advance_project(project, 'Proyecto Aprobado'),
        ):
            with self.assertRaises(ValueError):
                operation()
        self.assertEqual(self.store.expenses(project), [])
        self.assertEqual(self.store.commitments(project), [])

    def test_assigning_issued_budget_preserves_snapshot_and_document(self):
        project = self.store.create_project('Proyecto nuevo')
        bid = self.store.save_budget('ISSUED', '2026-12-01', 'Obra', 'Cliente')
        self.store.add_line(bid, self.store.items()[0]['id'], '2')
        self.store.issue(bid)
        self.store.document_bytes(bid, b'%PDF-historico')
        document = self.store.customer_document(bid)
        total = self.store.total(bid)
        self.assertEqual(self.store.assign_project_budget(project, bid), {'assigned': True})
        self.assertEqual(self.store.customer_document(bid), document)
        self.assertEqual(self.store.total(bid), total)
        self.assertEqual(self.store.document_bytes(bid), b'%PDF-historico')
        with self.assertRaises(ValueError):
            self.store.add_line(bid, self.store.items()[0]['id'], '3')

    def test_revision_cannot_become_base_of_another_project(self):
        original = self.store.save_budget('ORIGINAL', '2026-12-01', 'Obra', 'Cliente')
        self.store.add_line(original, self.store.items()[0]['id'], '1')
        self.store.issue(original)
        self.store.document_bytes(original, b'%PDF-original')
        self.store.mark_sent(original)
        revision = self.store.create_budget_revision(original, '2026-12-02')
        another_project = self.store.create_project('Otra obra')
        with self.assertRaises(ValueError):
            self.store.assign_project_budget(another_project, revision)
        row = next(p for p in self.store.projects() if p['id'] == another_project)
        self.assertIsNone(row['budget_id'])
        self.assertEqual(row['state'], 'Sin presupuesto')
        self.assertEqual(self.store.document_bytes(original), b'%PDF-original')

    def test_project_creation_rejects_invalid_or_inactive_clients(self):
        supplier = self.store.save_contact('Proveedor', 'PRO-S', 'Proveedor')
        inactive = self.store.save_contact('Cliente', 'CLI-I', 'Cliente inactivo', active=False)
        self.store.save_contact('Cliente', 'CLI-A', 'Cliente activo')
        for client_id in (supplier, inactive, -1, True, '1'):
            with self.subTest(client_id=client_id), self.assertRaises(ValueError):
                self.store.create_project('Obra', client_id)

    def test_technical_and_site_cannot_create(self):
        with self.store.db:
            for name, role in [('tech', 'Administrador'), ('site', 'Jefe de Terreno')]:
                self.store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                      (name, b'0', b'0', 1000, role))
        for actor in ('tech', 'site'):
            self.store.actor = actor
            with self.assertRaises(PermissionError):
                self.store.create_project('Obra')

    def test_historical_snapshot_is_validated_before_upgrade(self):
        from migrate_to_maria import validate_source_schema
        base = self.store.save_budget('BASE', '2026-12-01', 'Obra', 'Cliente')
        self.store.add_line(base, self.store.items()[0]['id'], '2')
        self.store.issue(base)
        self.store.document_bytes(base, b'%PDF-historico')
        self.store.mark_sent(base)
        self.store.close()
        db = sqlite3.connect(self.path)
        db.execute('PRAGMA foreign_keys=OFF')
        db.executescript("""DROP TABLE project_budget_links;
            CREATE TABLE projects_old(id INTEGER PRIMARY KEY,budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
              state TEXT NOT NULL CHECK(state IN ('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')),
              updated_at TEXT NOT NULL);
            INSERT INTO projects_old SELECT id,budget_id,state,updated_at FROM projects;
            DROP TABLE projects;
            ALTER TABLE projects_old RENAME TO projects;""")
        db.commit()
        before = hashlib.sha256(self.path.read_bytes()).hexdigest()
        validate_source_schema(db, legacy_projects=True)
        db.close()
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), before)
        self.store = Store(self.path)
        self.store.actor = 'owner'
        self.assertEqual(self.store.document_bytes(base), b'%PDF-historico')
        self.assertFalse(self.store.db.execute('PRAGMA foreign_key_check').fetchall())


class ProjectDraftMigrationTests(unittest.TestCase):
    def test_waiting_migration_preserves_projects_written_by_the_first_connection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'legacy.sqlite'

            class WaitingConnection(sqlite3.Connection):
                def execute(self, sql, parameters=()):
                    if sql == 'BEGIN IMMEDIATE':
                        with closing(sqlite3.connect(path)) as first:
                            first.execute('PRAGMA foreign_keys=ON')
                            upgrade_project_drafts(first)
                            with first:
                                first.execute(
                                    "INSERT INTO projects(id,state,updated_at,project_name,project_client,project_client_id) "
                                    "VALUES(2,'Sin presupuesto','2026-12-16','Obra nueva','Cliente nuevo',1)"
                                )
                    return super().execute(sql, parameters)

            with closing(sqlite3.connect(path, factory=WaitingConnection)) as waiting:
                waiting.executescript("""
                    PRAGMA foreign_keys=ON;
                    CREATE TABLE budgets(id INTEGER PRIMARY KEY);
                    CREATE TABLE contacts(id INTEGER PRIMARY KEY);
                    CREATE TABLE projects(
                        id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
                        state TEXT NOT NULL, updated_at TEXT NOT NULL);
                    INSERT INTO budgets VALUES(1);
                    INSERT INTO contacts VALUES(1);
                    INSERT INTO projects VALUES(1,1,'Enviado a cliente','2026-12-15');
                """)
                upgrade_project_drafts(waiting)
                projects = waiting.execute(
                    'SELECT id,budget_id,state,project_name,project_client,project_client_id FROM projects ORDER BY id'
                ).fetchall()
                self.assertEqual(projects, [
                    (1, 1, 'Enviado a cliente', '', '', None),
                    (2, None, 'Sin presupuesto', 'Obra nueva', 'Cliente nuevo', 1),
                ])
                self.assertFalse(waiting.execute('PRAGMA foreign_key_check').fetchall())
                self.assertEqual(waiting.execute('PRAGMA foreign_keys').fetchone(), (1,))
