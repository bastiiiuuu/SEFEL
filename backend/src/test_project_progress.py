"""Pruebas de la ponderación explícita del avance físico."""
import unittest
from decimal import Decimal

from project_progress import weighted_progress


class WeightedProgressTests(unittest.TestCase):
    def test_uses_unrounded_historical_direct_cost_as_weight(self):
        lines = [
            {'quantity': '2.5', 'unit_price': '100.0001', 'progress': '20'},
            {'quantity': '1', 'unit_price': '250.00025', 'progress': '80'},
        ]
        self.assertEqual(weighted_progress(lines), Decimal('50'))

    def test_unequal_partidas_are_weighted_by_contractual_cost(self):
        lines = [
            {'quantity': '2', 'unit_price': '50', 'progress': '20'},
            {'quantity': '3', 'unit_price': '100', 'progress': '80'},
        ]
        self.assertEqual(weighted_progress(lines), Decimal('65'))

    def test_missing_information_and_zero_weight_do_not_invent_progress(self):
        self.assertIsNone(weighted_progress([]))
        self.assertIsNone(weighted_progress([{'quantity': '1', 'unit_price': '0', 'progress': '0'}]))
        self.assertIsNone(weighted_progress([{'quantity': '1', 'unit_price': '2', 'progress': None}]))

    def test_incomplete_input_does_not_hide_an_invalid_line(self):
        with self.assertRaises(ValueError):
            weighted_progress([
                {'quantity': '1', 'unit_price': '2', 'progress': None},
                {'quantity': '-1', 'unit_price': '1', 'progress': '20'},
            ])

    def test_rejects_invalid_progress_and_non_exact_numbers(self):
        for value in ('-0.01', '100.01', 'NaN', 'Infinity', True, 12.5, 'no', '1' * 10000):
            with self.subTest(value=value), self.assertRaises(ValueError):
                weighted_progress([{'quantity': '1', 'unit_price': '1', 'progress': value}])
        for quantity, price in [('-1', '1'), ('1', '-1'), (1.0, '1')]:
            with self.subTest(quantity=quantity, price=price), self.assertRaises(ValueError):
                weighted_progress([{'quantity': quantity, 'unit_price': price, 'progress': '50'}])


import test_project_log as project_log_tests


class LegacyProgressPreparationTests(unittest.TestCase):
    def test_never_overwrites_marker_and_rejects_active_wal(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from upgrade_progress_snapshot import prepare
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / 'source.sqlite3', root / 'output.sqlite3'
            with self.assertRaisesRegex(ValueError, 'archivo regular'):
                prepare(root, destination, '0' * 64)
            self.assertFalse(destination.exists())
            source.write_bytes(b'synthetic snapshot bytes')
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            marker = destination.with_suffix('.sha256')
            marker.write_text('unchanged', encoding='ascii')
            with self.assertRaises(FileExistsError):
                prepare(source, destination, digest)
            self.assertFalse(destination.exists())
            self.assertEqual(marker.read_text(encoding='ascii'), 'unchanged')
            marker.unlink()
            Path(str(source) + '-wal').write_bytes(b'active')
            with self.assertRaisesRegex(ValueError, 'WAL activo'):
                prepare(source, destination, digest)
            self.assertFalse(destination.exists())
            self.assertFalse(marker.exists())


class ProjectProgressCases:
    setUp = project_log_tests.ProjectLogCases.setUp

    def test_assignment_history_and_financial_fields_are_not_disclosed(self):
        store = self.store
        project, other = self.projects
        project_budget = store.cost_project(project)['budget_id']
        other_budget = store.cost_project(other)['budget_id']
        line = store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (project_budget,)).fetchone()['id']
        foreign_line = store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (other_budget,)).fetchone()['id']
        with store.db:
            store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (project, 'site'))
        store.actor = 'site'
        initial = store.project_progress(project)
        self.assertIsNone(initial['overall'])
        self.assertIsNone(initial['lines'][0]['progress'])
        store.add_project_progress(project, line, '25.5', 'Excavación parcial')
        store.add_project_progress(project, line, '40', 'Revisión de terreno')
        result = store.project_progress(project)
        self.assertEqual(result['overall'], Decimal('40'))
        self.assertEqual(result['lines'][0]['progress'], Decimal('40'))
        self.assertEqual(result['lines'][0]['observation'], 'Revisión de terreno')
        history = store.project_progress_history(project, limit=1)
        self.assertEqual(history[0]['progress'], Decimal('40'))
        self.assertEqual(store.project_progress_history(project, before_id=history[0]['id'])[0]['progress'], Decimal('25.5'))
        self.assertNotIn('account', history[0])
        self.assertNotIn('unit_price', result['lines'][0])
        self.assertNotIn('weight', result['lines'][0])
        with self.assertRaises(PermissionError):
            store.project_progress(other)
        with self.assertRaises(PermissionError):
            store.project_progress_history(other)
        with self.assertRaises(ValueError):
            store.add_project_progress(project, foreign_line, '20', '')
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (project, 'site'))
        with self.assertRaises(PermissionError):
            store.project_progress(project)
        with self.assertRaises(PermissionError):
            store.add_project_progress(project, line, '50', '')
        store.actor = 'technical'
        with self.assertRaises(PermissionError):
            store.project_progress(project)
        store.actor = 'manager'
        self.assertEqual(store.db.execute('SELECT COUNT(*) AS n FROM project_progress_entries WHERE project_id=?',
                                          (project,)).fetchone()['n'], 2)

    def test_all_partidas_must_be_reported_before_overall_is_computed(self):
        store = self.store
        bid = store.save_budget('PROGRESS-C', '2026-12-13', 'Obra ponderada', 'Cliente sintético')
        second = store.save_item('PROGRESS-ITEM', 'Partida secundaria', 'Descripción sintética', 'm2')
        store.set_component(second, store.resources()[0]['id'], '1')
        items = store.items()[:2]
        self.assertEqual(len(items), 2)
        for item in items:
            store.add_line(bid, item['id'], '1')
        store.issue(bid)
        store.document_bytes(bid, b'%PDF-test-immutable')
        store.mark_sent(bid)
        project = next(row['id'] for row in store.projects() if row['budget_id'] == bid)
        lines = store.rows('SELECT id,quantity,unit_price FROM budget_lines WHERE budget_id=? ORDER BY id', (bid,))
        store.add_project_progress(project, lines[0]['id'], '25', '')
        self.assertIsNone(store.project_progress(project)['overall'])
        store.add_project_progress(project, lines[1]['id'], '75', '')
        weights = [Decimal(row['quantity']) * Decimal(row['unit_price']) for row in lines]
        from decimal import localcontext
        with localcontext(prec=64):
            expected = (weights[0] * Decimal(25) + weights[1] * Decimal(75)) / sum(weights)
        self.assertEqual(store.project_progress(project)['overall'], expected)

    def test_invalid_progress_and_atomic_audit(self):
        from unittest.mock import patch
        store = self.store
        project = self.projects[0]
        budget = store.cost_project(project)['budget_id']
        line = store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
        for value in ('-1', '100.01', 'NaN', True, '1.12345'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                store.add_project_progress(project, line, value, '')
        self.assertEqual(store.project_progress_history(project, before_id=2**63 - 1), [])
        for options in ({'before_id': 0}, {'before_id': 2**63}, {'limit': True}, {'limit': 101}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                store.project_progress_history(project, **options)
        with patch.object(store, 'event', side_effect=RuntimeError('Fallo de auditoría')):
            with self.assertRaises(RuntimeError):
                store.add_project_progress(project, line, '25', '')
        self.assertIsNone(store.project_progress(project)['overall'])
        with store.db:
            store.db.execute("UPDATE projects SET state='Proyecto Finalizado' WHERE id=?", (project,))
        with self.assertRaisesRegex(ValueError, 'solo lectura'):
            store.add_project_progress(project, line, '25', '')


class SQLiteProjectProgressTests(ProjectProgressCases, unittest.TestCase):
    open_store = project_log_tests.SQLiteProjectLogTests.open_store


@unittest.skipUnless(__import__('os').environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaProjectProgressTests(ProjectProgressCases, unittest.TestCase):
    new_database = project_log_tests.MariaProjectLogTests.new_database

    def open_store(self, source):
        from maria_store import MariaStore
        from migrate_to_maria import migrate
        self.config = self.new_database()
        migrate(source.path, self.config, self.root / 'migration.json')
        store = MariaStore(self.config, self.root / 'cache')
        self.addCleanup(lambda: store.close() if store.db.raw.open else None)
        return store

    def test_api_with_mariadb_enforces_project_scope_and_stale_writes(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        from maria_store import MariaStore
        from workers import password_material
        from wire import decode

        password = 'synthetic-password-2026'
        project, other = self.projects
        budget = self.store.cost_project(project)['budget_id']
        line = self.store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
        with self.store.db:
            for account in ('site', 'manager'):
                self.store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                      (*password_material(password + account), account))
            self.store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (project, 'site'))
        self.store.close()
        app = create_app(self.root / 'source.sqlite3', self.root / 'sessions.sqlite3',
                         store_factory=lambda: MariaStore(self.config, self.root / 'api-cache'),
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name': 'site', 'password': password + 'site'})
            self.assertEqual(login.status_code, 200, login.text)
            headers = {'Authorization': 'Bearer ' + login.json()['token']}
            def call(method, args, extra=None):
                return client.post('/v1/call', headers={**headers, **(extra or {})}, json={'method':method,'args':args})
            current = call('project_progress', [project])
            self.assertEqual(current.status_code, 200)
            self.assertEqual(call('project_progress', [other]).status_code, 403)
            revision = current.headers['X-SEFEL-Revision']
            saved = call('add_project_progress', [project, line, '33.25', 'Informe'], {'If-Match':revision})
            self.assertEqual(saved.status_code, 200, saved.text)
            self.assertEqual(call('add_project_progress', [project, line, '40', ''], {'If-Match':revision}).status_code, 409)
            self.assertEqual(decode(call('project_progress', [project]).json())['overall'], Decimal('33.25'))
            manager_login = client.post('/v1/login', json={'name':'manager', 'password':password + 'manager'})
            self.assertEqual(manager_login.status_code, 200, manager_login.text)
            manager_headers = {'Authorization':'Bearer ' + manager_login.json()['token']}
            current = call('project_progress', [project])
            revision = current.headers['X-SEFEL-Revision']
            manager_write = client.post('/v1/call', headers={**manager_headers, 'If-Match':revision},
                                        json={'method':'add_project_progress','args':[project,line,'40','Otra sesión']})
            self.assertEqual(manager_write.status_code, 200, manager_write.text)
            self.assertEqual(call('add_project_progress', [project, line, '70', ''], {'If-Match':revision}).status_code, 409)
            self.assertEqual(decode(call('project_progress', [project]).json())['overall'], Decimal('40'))
            history = call('project_progress_history', [project])
            self.assertEqual(history.status_code, 200)
            self.assertEqual([item['progress'] for item in decode(history.json())], [Decimal('40'), Decimal('33.25')])
            self.assertEqual(call('project_progress_history', [project, 2**63]).status_code, 422)
            self.assertEqual(call('project_progress_history', [other]).status_code, 403)

    def test_migration_creates_table_for_existing_schema(self):
        from pathlib import Path
        script = Path(__file__).resolve().parents[2] / 'database' / '015_project_progress.sql'
        self.store.db.execute('DROP TABLE project_progress_entries')
        for statement in script.read_text(encoding='utf-8').split(';'):
            if statement.strip():
                self.store.db.execute(statement)
        project = self.projects[0]
        budget = self.store.cost_project(project)['budget_id']
        line = self.store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
        self.store.add_project_progress(project, line, '50', 'Medición registrada')
        self.assertEqual(self.store.project_progress(project)['overall'], Decimal('50'))

    def test_scheduled_backup_keeps_previous_copy_when_progress_is_invalid(self):
        from contextlib import closing
        from hashlib import file_digest
        from maria_store import Connection
        from server_backup import backup

        project = self.projects[0]
        budget = self.store.cost_project(project)['budget_id']
        line = self.store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
        entry = self.store.add_project_progress(project, line, '25', 'Medición válida')
        self.store.close()

        destination = self.root / 'scheduled'
        previous = backup(self.config, destination)
        marker = previous.with_suffix('.sha256')
        expected = marker.read_text(encoding='ascii')
        with closing(Connection(self.config)) as db:
            db.execute(
                'INSERT INTO project_progress_entries(project_id,budget_line_id,account,created_at,progress,observation) '
                'SELECT project_id,budget_line_id,account,created_at,?,observation FROM project_progress_entries WHERE id=?',
                ('110', entry),
            )

        with self.assertRaisesRegex(ValueError, 'avance físico inválidos'):
            backup(self.config, destination)

        self.assertEqual(set(destination.iterdir()), {previous, marker})
        self.assertEqual(marker.read_text(encoding='ascii'), expected)
        with previous.open('rb') as snapshot:
            self.assertEqual(file_digest(snapshot, 'sha256').hexdigest(), expected)

    def test_backup_restore_sanitization_and_corruption_rejection(self):
        from contextlib import closing
        import sqlite3
        from backup_exports import sanitize_business_backup
        from maria_store import MariaStore
        from migrate_to_maria import migrate

        project = self.projects[0]
        budget = self.store.cost_project(project)['budget_id']
        line = self.store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
        self.store.add_project_progress(project, line, '25.25', 'Partida ejecutada')
        backup = self.root / 'snapshot.sqlite3'
        self.store.backup(backup)
        target = self.new_database()
        migrate(backup, target, self.root / 'restore.json')
        with closing(MariaStore(target, self.root / 'restored-cache')) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.project_progress(project)['overall'], Decimal('25.25'))
            with self.assertRaisesRegex(ValueError, 'protegido'):
                with restored.db:
                    restored.db.execute("UPDATE project_progress_entries SET progress='99'")

        sanitized = self.root / 'business.sqlite3'
        sanitized.write_bytes(backup.read_bytes())
        sanitize_business_backup(sanitized)
        with closing(sqlite3.connect(sanitized)) as db:
            self.assertEqual(db.execute('SELECT account,progress FROM project_progress_entries').fetchone(), (None, '25.25'))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE project_progress_entries SET progress='99'")

        corrupted = self.root / 'corrupted.sqlite3'
        corrupted.write_bytes(backup.read_bytes())
        with closing(sqlite3.connect(corrupted)) as db, db:
            db.execute('DROP TRIGGER keep_project_progress_update')
            db.execute("UPDATE project_progress_entries SET progress='110'")
        invalid_target = self.new_database()
        with self.assertRaisesRegex(ValueError, 'avance físico inválidos'):
            migrate(corrupted, invalid_target, self.root / 'invalid.json')

        crossed = self.root / 'crossed.sqlite3'
        crossed.write_bytes(backup.read_bytes())
        other_budget = self.store.cost_project(self.projects[1])['budget_id']
        foreign_line = self.store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (other_budget,)).fetchone()['id']
        with closing(sqlite3.connect(crossed)) as db, db:
            db.execute('DROP TRIGGER keep_project_progress_update')
            db.execute('UPDATE project_progress_entries SET budget_line_id=?', (foreign_line,))
        crossed_target = self.new_database()
        with self.assertRaisesRegex(ValueError, 'avance físico inválidos'):
            migrate(crossed, crossed_target, self.root / 'crossed.json')

        legacy = self.root / 'legacy.sqlite3'
        legacy.write_bytes(backup.read_bytes())
        with closing(sqlite3.connect(legacy)) as db:
            db.executescript("""
                DROP TABLE project_progress_entries;
                DROP TABLE project_budget_links;
                CREATE TABLE projects_old(
                    id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
                    state TEXT NOT NULL CHECK(state IN ('Enviado a cliente','Proyecto Aprobado',
                        'Proyecto en Ejecución','Proyecto Finalizado')), updated_at TEXT NOT NULL);
                INSERT INTO projects_old SELECT id,budget_id,state,updated_at FROM projects;
                DROP TABLE projects;
                ALTER TABLE projects_old RENAME TO projects;
            """)
        legacy_target = self.new_database()
        with self.assertRaisesRegex(ValueError, 'estructura de origen'):
            migrate(legacy, legacy_target, self.root / 'legacy.json')
        import hashlib
        from upgrade_progress_snapshot import prepare
        source_hash = hashlib.sha256(legacy.read_bytes()).hexdigest()
        upgraded = self.root / 'upgraded.sqlite3'
        with self.assertRaisesRegex(ValueError, 'no coincide'):
            prepare(legacy, upgraded, '0' * 64)
        self.assertFalse(upgraded.exists())
        self.assertFalse(upgraded.with_suffix('.sha256').exists())
        output_hash = prepare(legacy, upgraded, source_hash)
        self.assertEqual(hashlib.sha256(legacy.read_bytes()).hexdigest(), source_hash)
        self.assertEqual(hashlib.sha256(upgraded.read_bytes()).hexdigest(), output_hash)
        self.assertEqual(upgraded.with_suffix('.sha256').read_text(encoding='ascii'), output_hash)
        with closing(sqlite3.connect(upgraded)) as db:
            self.assertEqual([column[1] for column in db.execute('PRAGMA table_info(projects)')],
                             ['id', 'budget_id', 'state', 'updated_at'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_progress_entries').fetchone()[0], 0)
        with self.assertRaises(FileExistsError):
            prepare(legacy, upgraded, source_hash)
        incomplete = self.root / 'incomplete.sqlite3'
        incomplete.write_bytes(legacy.read_bytes())
        with closing(sqlite3.connect(incomplete)) as db, db:
            db.execute('DROP TABLE company')
        invalid_upgrade = self.root / 'invalid-upgrade.sqlite3'
        with self.assertRaisesRegex(ValueError, 'estructura de origen'):
            prepare(incomplete, invalid_upgrade, hashlib.sha256(incomplete.read_bytes()).hexdigest())
        self.assertFalse(invalid_upgrade.exists())
        self.assertFalse(invalid_upgrade.with_suffix('.sha256').exists())

        upgraded_target = self.new_database()
        migrate(upgraded, upgraded_target, self.root / 'upgraded.json')
        with closing(MariaStore(upgraded_target, self.root / 'upgraded-cache')) as restored:
            restored.actor = 'manager'
            self.assertIsNone(restored.project_progress(project)['overall'])


if __name__ == '__main__':
    unittest.main()
