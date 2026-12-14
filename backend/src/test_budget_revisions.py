import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from core import Store, now
from documents import build_pdf
from maria_store import MariaStore
from migrate_to_maria import migrate
from workers import password_material


class BudgetRevisionCases:
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'source.sqlite3'
        with closing(Store(self.path)) as source:
            with source.db:
                for name, role in (('manager', 'Cargo Mayor'), ('terrain', 'Jefe de Terreno')):
                    source.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                      (name, b'0', b'0', 1000, role))
            source.actor = 'manager'
            self.rid = source.save_resource('REC-ORIG', 'Material sintético', 'Material', 'kg', '0.49')
            iid = source.save_item('PAR-ORIG', 'Partida sintética', 'Descripción', 'm2')
            source.set_component(iid, self.rid, '1')
            self.original = source.save_budget('PRE-ORIG', '2026-11-24', 'Proyecto sintético', 'Cliente sintético')
            source.add_line(self.original, iid, '3')
            source.issue(self.original)
            self.original_pdf = self.retain_pdf(source, self.original)
        self.set_up_storage()

    def connect(self):
        store = self.open_store()
        store.actor = 'manager'
        return closing(store)

    def retain_pdf(self, store, bid):
        return store.document_bytes(bid, build_pdf(store.customer_document(bid)))

    def test_correct_and_reissue_without_repricing_or_changing_the_original(self):
        with self.connect() as store:
            original_header = store.budget(self.original)
            original_lines = store.lines(self.original)
            store.save_resource('REC-ORIG', 'Material sintético', 'Material', 'kg', '0.69', False, self.rid)
            revised = store.create_budget_revision(self.original, '2026-11-28')
            self.assertEqual(store.budget(revised)['status'], 'En elaboración')
            line, = store.lines(revised)
            self.assertEqual(line['breakdown'], original_lines[0]['breakdown'])
            self.assertEqual(line['unit_price'], '0.49')
            with self.assertRaisesRegex(ValueError, 'pertenece'):
                store.update_revision_quantity(revised, original_lines[0]['id'], '2')
            store.update_revision_quantity(revised, line['id'], '2')
            self.assertEqual(store.total(revised), Decimal('0.98'))
            store.issue(revised)
            revised_pdf = self.retain_pdf(store, revised)
            self.assertNotEqual(revised_pdf, self.original_pdf)
            self.assertEqual(store.budget(self.original), original_header)
            self.assertEqual(store.lines(self.original), original_lines)
            self.assertEqual(store.total(self.original), Decimal('1.47'))
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)
            with self.assertRaisesRegex(ValueError, 'solo lectura'):
                store.update_revision_quantity(revised, line['id'], '10')
            later = store.create_budget_revision(revised, '2026-11-29')
            family = store.budget_revision_history(later)
            self.assertEqual([row['id'] for row in family], [self.original, revised, later])
            self.assertEqual([row['parent_id'] for row in family], [None, self.original, revised])
            self.assertEqual(family[-1]['created_by'], 'manager')

    def test_editing_revision_with_budget_rpc_keeps_the_saved_apu(self):
        from fastapi.testclient import TestClient

        from api_server import create_app

        password = secrets.token_urlsafe(20)
        with self.connect() as store:
            original, = store.lines(self.original)
            revised = store.create_budget_revision(self.original, '2026-11-28')
            store.save_resource('REC-ORIG', 'Material sintético', 'Material', 'kg', '0.69', rid=self.rid)
            duplicate = store.duplicate_budget(self.original, '2026-11-29')
            self.assertEqual(store.total(duplicate), Decimal('2.07'))
            new_item = store.save_item('PAR-NUEVA', 'Partida nueva', 'Descripción', 'm2')
            store.set_component(new_item, self.rid, '1')
            with store.db:
                store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                 (*password_material(password), 'manager'))

        app = create_app(self.path, self.root / 'sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name': 'manager', 'password': password})
            self.assertEqual(login.status_code, 200)
            headers = {'Authorization': 'Bearer ' + login.json()['token']}
            for item, quantity in ((original['item_id'], '2'), (new_item, '1')):
                opened = client.post('/v1/call', headers=headers, json={'method': 'lines', 'args': [revised]})
                self.assertEqual(opened.status_code, 200)
                saved = client.post('/v1/call', headers={**headers, 'If-Match': opened.headers['X-SEFEL-Budget-Revision']},
                                    json={'method': 'add_line', 'args': [revised, item, quantity]})
                self.assertEqual(saved.status_code, 200, saved.text)

        with self.connect() as store:
            revised_lines = {line['item_id']: line for line in store.lines(revised)}
            historical = revised_lines[original['item_id']]
            self.assertEqual(historical['unit_price'], original['unit_price'])
            self.assertEqual(historical['breakdown'], original['breakdown'])
            self.assertEqual(historical['quantity'], '2')
            self.assertEqual(revised_lines[new_item]['subtotal'], '0.69')
            self.assertEqual(store.total(revised), Decimal('1.67'))
            store.issue(revised)
            self.assertEqual(store.total(revised), Decimal('1.67'))
            self.assertEqual(store.lines(self.original), [original])
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)

    def test_one_project_per_family_and_immutable_lineage(self):
        with self.connect() as store:
            revised = store.create_budget_revision(self.original, '2026-11-28')
            store.issue(revised)
            self.retain_pdf(store, revised)
            store.mark_sent(self.original)
            with self.assertRaisesRegex(ValueError, 'Ya existe un proyecto'):
                store.mark_sent(revised)
            self.assertEqual([row['budget_id'] for row in store.projects()], [self.original])
            for statement in ('UPDATE budget_revisions SET created_by=\'otro\' WHERE budget_id=?',
                              'DELETE FROM budget_revisions WHERE budget_id=?'):
                with self.assertRaises((sqlite3.IntegrityError, ValueError)), store.db:
                    store.db.execute(statement, (revised,))
            self.assertEqual(store.budget_revision_history(revised)[1]['parent_id'], self.original)

    def test_sending_requires_intact_customer_pdf(self):
        with self.connect() as store:
            revised = store.create_budget_revision(self.original, '2026-11-28')
            store.issue(revised)
            with self.assertRaisesRegex(ValueError, 'Genera primero el PDF'):
                store.mark_sent(revised)

            with store.db:
                store.db.execute(
                    'INSERT INTO customer_documents VALUES(?,?,?,?)',
                    (revised, self.original_pdf + b'\n', hashlib.sha256(self.original_pdf).hexdigest(), now()),
                )
            with self.assertRaisesRegex(ValueError, 'verificación de integridad'):
                store.document_bytes(revised)
            with self.assertRaisesRegex(ValueError, 'verificación de integridad'):
                store.mark_sent(revised)
            self.assertEqual(store.projects(), [])
            sent_events = 'SELECT detail FROM audit WHERE event=?'
            self.assertEqual(store.rows(sent_events, ('registrar envío a cliente',)), [])

            store.mark_sent(self.original)
            self.assertEqual([row['budget_id'] for row in store.projects()], [self.original])
            self.assertEqual(store.rows(sent_events, ('registrar envío a cliente',)), [{'detail': str(self.original)}])
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)

    def test_pdf_read_and_dispatch_require_a_pdf_even_with_a_valid_hash(self):
        with self.connect() as store:
            revised = store.create_budget_revision(self.original, '2026-11-28')
            store.issue(revised)
            content = b'Documento de texto'
            with store.db:
                store.db.execute(
                    'INSERT INTO customer_documents VALUES(?,?,?,?)',
                    (revised, content, hashlib.sha256(content).hexdigest(), now()),
                )
            with self.assertRaisesRegex(ValueError, 'integridad'):
                store.document_bytes(revised)
            with self.assertRaisesRegex(ValueError, 'integridad'):
                store.mark_sent(revised)
            self.assertEqual(store.projects(), [])
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)

    def test_failed_creation_and_unauthorized_calls_leave_history_unchanged(self):
        with self.connect() as store:
            draft = store.save_budget(None, '2026-11-27', 'Proyecto sintético')
            with self.assertRaisesRegex(ValueError, 'emitido'):
                store.create_budget_revision(draft, '2026-11-28')
            store.actor = 'terrain'
            with self.assertRaises(PermissionError):
                store.budget_revision_history(self.original)
            with self.assertRaises(PermissionError):
                store.create_budget_revision(self.original, '2026-11-28')
            with self.assertRaises(PermissionError):
                store.update_revision_quantity(draft, 1, '1')
            store.actor = 'manager'
            before = store.budgets()
            with patch.object(store, 'event', side_effect=RuntimeError('Falla sintética')):
                with self.assertRaises(RuntimeError):
                    store.create_budget_revision(self.original, '2026-11-28')
            self.assertEqual(store.budgets(), before)
            self.assertEqual([row['id'] for row in store.budget_revision_history(self.original)], [self.original])
            self.assertEqual(store.db.execute('SELECT COUNT(*) AS n FROM budget_lines').fetchone()['n'], 1)

    def test_api_revision_creation_preserves_issued_pdf_and_enforces_scope(self):
        from fastapi.testclient import TestClient
        from api_server import create_app

        password = 'synthetic-password-2026'
        with self.connect() as store:
            with store.db:
                for account in ('manager', 'terrain'):
                    store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                     (*password_material(password), account))
        app = create_app(self.path, self.root / 'revision-sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            def login(account):
                result = client.post('/v1/login', json={'name': account, 'password': password})
                self.assertEqual(result.status_code, 200, result.text)
                return {'Authorization': 'Bearer ' + result.json()['token']}
            manager, terrain = login('manager'), login('terrain')
            def invoke(headers, method, args=(), revision=None):
                request_headers = dict(headers)
                if revision is not None:
                    request_headers['If-Match'] = revision
                return client.post('/v1/call', headers=request_headers, json={'method':method,'args':list(args)})
            current = invoke(manager, 'role').headers['X-SEFEL-Revision']
            denied = invoke(terrain, 'create_budget_revision', [self.original, '2026-12-12'], current)
            self.assertEqual(denied.status_code, 403)
            created = invoke(manager, 'create_budget_revision', [self.original, '2026-12-12'], current)
            self.assertEqual(created.status_code, 200, created.text)
            revision = created.json()
            snapshot = [invoke(manager, method, [revision]) for method in ('budget', 'lines', 'total')]
            self.assertTrue(all(response.status_code == 200 for response in snapshot))
            self.assertEqual(len({response.headers['X-SEFEL-Budget-Revision'] for response in snapshot}), 1)
            stale = invoke(manager, 'create_budget_revision', [self.original, '2026-12-12'], current)
            self.assertEqual(stale.status_code, 409)
            history = invoke(manager, 'budget_revision_history', [revision])
            self.assertEqual(history.status_code, 200)
            self.assertEqual([row['id'] for row in history.json()], [self.original, revision])
            self.assertEqual(history.json()[1]['parent_id'], self.original)
        with self.connect() as store:
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)
            self.assertEqual(store.total(self.original), Decimal('1.47'))
            self.assertEqual(store.total(revision), Decimal('1.47'))

    def test_parallel_creation_keeps_codes_and_lineage_consistent(self):
        barrier = Barrier(2)

        def create(date):
            barrier.wait(timeout=10)
            with self.connect() as store:
                return store.create_budget_revision(self.original, date)

        with ThreadPoolExecutor(max_workers=2) as pool:
            revisions = list(pool.map(create, ('2026-11-28', '2026-11-29')))
        with self.connect() as store:
            family = store.budget_revision_history(self.original)
            self.assertEqual({row['id'] for row in family[1:]}, set(revisions))
            self.assertEqual(len({row['code'] for row in family}), 3)
            self.assertEqual([row['parent_id'] for row in family[1:]], [self.original, self.original])
            self.assertEqual([store.total(bid) for bid in revisions], [Decimal('1.47')] * 2)


class SQLiteBudgetRevisionTests(BudgetRevisionCases, unittest.TestCase):
    def set_up_storage(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('DROP TABLE budget_revisions')

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaBudgetRevisionTests(BudgetRevisionCases, unittest.TestCase):
    def set_up_storage(self):
        import pymysql

        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        self.config['database'] = 'sefel_test_revisions_' + token
        connection = pymysql.connect(host=self.config['host'], port=self.config['port'], user=self.config['user'],
                                     password=self.config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{self.config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, self.config.copy(), 'revisions', token)
        migrate(self.path, self.config, self.root / 'migration.json')

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')

    def test_api_total_revision_and_value_share_mariadb_snapshot(self):
        from fastapi.testclient import TestClient
        from api_server import create_app

        password = 'synthetic-password-2026'
        with self.connect() as store:
            draft = store.create_budget_revision(self.original, '2026-12-12')
            item = store.lines(draft)[0]['item_id']
            with store.db:
                store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                 (*password_material(password), 'manager'))
        app = create_app(self.path, self.root / 'atomic-sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name':'manager','password':password})
            self.assertEqual(login.status_code, 200)
            headers = {'Authorization':'Bearer ' + login.json()['token']}
            request = lambda method: client.post('/v1/call', headers=headers, json={'method':method,'args':[draft]})
            before = request('total')
            self.assertEqual(before.status_code, 200)
            original_lines = MariaStore.lines
            changed = []
            def interleaved(store, bid):
                rows = original_lines(store, bid)
                if not changed:
                    changed.append(True)
                    import pymysql
                    with closing(pymysql.connect(host=self.config['host'], port=self.config['port'],
                            user=self.config['user'], password=self.config['password'], database=self.config['database'],
                            autocommit=True)) as writer, writer.cursor() as cursor:
                        cursor.execute('UPDATE budget_lines SET quantity=%s WHERE budget_id=%s AND item_id=%s',
                                       ('4', draft, item))
                return rows
            with patch.object(MariaStore, 'lines', interleaved):
                during = request('total')
            self.assertEqual(during.status_code, 200, during.text)
            self.assertEqual(during.json(), before.json())
            self.assertEqual(during.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])
            after = request('total')
            self.assertNotEqual(after.json(), before.json())
            self.assertNotEqual(after.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])

    def test_api_lines_and_revision_share_snapshot_during_external_write(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        import pymysql

        password = 'synthetic-password-2026'
        with self.connect() as store:
            draft = store.create_budget_revision(self.original, '2026-12-12')
            item = store.lines(draft)[0]['item_id']
            with store.db:
                store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                 (*password_material(password), 'manager'))
        app = create_app(self.path, self.root / 'atomic-lines-sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name':'manager','password':password})
            self.assertEqual(login.status_code, 200)
            headers = {'Authorization':'Bearer ' + login.json()['token']}
            request = lambda: client.post('/v1/call', headers=headers, json={'method':'lines','args':[draft]})
            before = request()
            self.assertEqual(before.status_code, 200)
            original_lines = MariaStore.lines
            changed = []
            def interleaved(store, bid):
                rows = original_lines(store, bid)
                if not changed:
                    changed.append(True)
                    with closing(pymysql.connect(host=self.config['host'], port=self.config['port'],
                            user=self.config['user'], password=self.config['password'], database=self.config['database'],
                            autocommit=True)) as writer, writer.cursor() as cursor:
                        cursor.execute('UPDATE budget_lines SET quantity=%s WHERE budget_id=%s AND item_id=%s',
                                       ('4', draft, item))
                return rows
            with patch.object(MariaStore, 'lines', interleaved):
                during = request()
            self.assertEqual(during.status_code, 200, during.text)
            self.assertEqual(during.json(), before.json())
            self.assertEqual(during.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])
            after = request()
            self.assertNotEqual(after.json(), before.json())
            self.assertNotEqual(after.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])

    def test_api_budget_revision_tracks_header_snapshot_during_external_write(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        import pymysql

        password = 'synthetic-password-2026'
        with self.connect() as store:
            draft = store.create_budget_revision(self.original, '2026-12-12')
            with store.db:
                store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                                 (*password_material(password), 'manager'))
        app = create_app(self.path, self.root / 'atomic-header-sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name':'manager','password':password})
            self.assertEqual(login.status_code, 200)
            headers = {'Authorization':'Bearer ' + login.json()['token']}
            request = lambda: client.post('/v1/call', headers=headers, json={'method':'budget','args':[draft]})
            before = request()
            self.assertEqual(before.status_code, 200)
            original_budget = MariaStore.budget
            changed = []
            def interleaved(store, bid):
                result = original_budget(store, bid)
                if not changed:
                    changed.append(True)
                    with closing(pymysql.connect(host=self.config['host'], port=self.config['port'],
                            user=self.config['user'], password=self.config['password'], database=self.config['database'],
                            autocommit=True)) as writer, writer.cursor() as cursor:
                        cursor.execute('UPDATE budgets SET project=%s WHERE id=%s', ('Cambio externo', draft))
                return result
            with patch.object(MariaStore, 'budget', interleaved):
                during = request()
            self.assertEqual(during.status_code, 200, during.text)
            self.assertEqual(during.json(), before.json())
            self.assertEqual(during.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])
            after = request()
            self.assertEqual(after.json()['project'], 'Cambio externo')
            self.assertNotEqual(after.headers['X-SEFEL-Budget-Revision'], before.headers['X-SEFEL-Budget-Revision'])

    def test_installation_migration_and_restore_preserve_original_and_revision(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE budget_revisions')
            script = Path(__file__).resolve().parents[2] / 'database' / '006_budget_revisions.sql'
            statements = [statement for statement in script.read_text(encoding='utf-8').split(';') if statement.strip()]
            for statement in statements:
                store.db.execute(statement)
            revised = store.create_budget_revision(self.original, '2026-11-29')
            store.issue(revised)
            revised_pdf = self.retain_pdf(store, revised)
            for statement in statements:
                store.db.execute(statement)
            expected = store.budget_revision_history(revised)
            backup = self.root / 'backup.sqlite3'
            store.backup(backup)
        with closing(Store(backup)) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.budget_revision_history(revised), expected)
            self.assertEqual(restored.document_bytes(self.original), self.original_pdf)
            self.assertEqual(restored.document_bytes(revised), revised_pdf)
            self.assertEqual(restored.db.execute('PRAGMA foreign_key_check').fetchall(), [])
