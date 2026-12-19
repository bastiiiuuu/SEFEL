import io
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader

from core import Store
from documents import build_pdf
from maria_store import MariaStore
from migrate_to_maria import migrate


class QuoteValidityCases:
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / 'source.sqlite3'
        with closing(Store(self.path)) as source:
            with source.db:
                for account, role in (('manager', 'Cargo Mayor'), ('terrain', 'Jefe de Terreno'),
                                      ('technical', 'Administrador')):
                    source.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                      (account, b'0', b'0', 1000, role))
            source.actor = 'manager'
            source.seed_demo()
            self.item = source.items()[0]['id']
            self.original = self.draft(source)
            source.issue(self.original)
            self.original_pdf = self.pdf(source, self.original)
        self.prepare_storage()

    def connect(self):
        store = self.open_store()
        store.actor = 'manager'
        return closing(store)

    def draft(self, store, client='Cliente sintético'):
        bid = store.save_budget(None, '2028-01-31', 'Trabajo sintético', client)
        store.add_line(bid, self.item, '2')
        return bid

    def pdf(self, store, bid):
        return store.document_bytes(bid, build_pdf(store.customer_document(bid)))

    def test_default_configuration_and_pdf_are_frozen_only_for_new_quotes(self):
        with self.connect() as store:
            self.assertEqual(store.quote_validity_days(), 30)
            first = self.draft(store)
            store.issue_quote_with_validity(first, '2028-02-01', 30)
            first_pdf = self.pdf(store, first)
            reader = PdfReader(io.BytesIO(first_pdf))
            self.assertIn('Vigencia del 2028-02-01 al 2028-03-01', reader.pages[0].extract_text())
            store.set_quote_validity_days(10)
            second = self.draft(store)
            store.issue_quote_with_validity(second, '2028-02-01', 10)
            self.assertEqual(store.customer_document(first)['validity']['valid_until'], '2028-03-01')
            self.assertEqual(store.customer_document(second)['validity']['valid_until'], '2028-02-10')
            self.assertEqual(store.document_bytes(first), first_pdf)
            self.assertEqual(store.document_bytes(self.original), self.original_pdf)
            self.assertNotIn('validity', store.customer_document(self.original))
            self.assertEqual(store.quote_validity(self.original, '2028-03-01', 10),
                             {'status': 'sin_vigencia_registrada'})

    def test_calendar_boundaries_and_expiry_list_leave_project_state_unchanged(self):
        with self.connect() as store:
            bid = self.draft(store)
            store.issue_quote_with_validity(bid, '2028-02-01', 30)
            self.pdf(store, bid)
            store.mark_sent(bid)
            initial = store.projects()
            cases = [('2028-01-31', 40, 'programada'), ('2028-02-20', 5, 'vigente'),
                     ('2028-02-20', 10, 'vence_pronto'), ('2028-03-01', 0, 'vence_pronto'),
                     ('2028-03-02', 10, 'vencida')]
            for as_of, window, status in cases:
                with self.subTest(as_of=as_of, window=window):
                    self.assertEqual(store.quote_validity(bid, as_of, window)['status'], status)
                    self.assertEqual([row['id'] for row in store.expiring_quotes(as_of, window)],
                                     [bid] if status == 'vence_pronto' else [])
            self.assertEqual(store.expiring_quotes('2028-03-01', 0)[0]['days_remaining'], 0)
            self.assertEqual(store.projects(), initial)
            self.assertEqual(store.budget(bid)['status'], 'Emitido')

    def test_reissuing_a_revision_keeps_original_pdf_and_independent_expiry(self):
        with self.connect() as store:
            original_id = self.draft(store)
            store.issue_quote_with_validity(original_id, '2028-02-01', 30)
            original_pdf = self.pdf(store, original_id)
            original_total = store.total(original_id)
            store.mark_sent(original_id)
            original_projects = store.projects()

            revised_id = store.create_budget_revision(original_id, '2028-02-21')
            line, = store.lines(revised_id)
            store.update_revision_quantity(revised_id, line['id'], '3')
            self.assertEqual(store.quote_validity(revised_id, '2028-02-21', 7),
                             {'status': 'sin_vigencia_registrada'})
            store.set_quote_validity_days(10)
            store.issue_quote_with_validity(revised_id, '2028-02-21', 10)
            revised_pdf = self.pdf(store, revised_id)

            self.assertEqual(store.customer_document(original_id)['validity']['valid_until'], '2028-03-01')
            self.assertEqual(store.customer_document(revised_id)['validity']['valid_until'], '2028-03-01')
            self.assertEqual(store.customer_document(original_id)['validity']['days'], 30)
            self.assertEqual(store.customer_document(revised_id)['validity']['days'], 10)
            self.assertEqual(store.total(original_id), original_total)
            self.assertNotEqual(store.total(revised_id), original_total)
            self.assertEqual(store.document_bytes(original_id), original_pdf)
            self.assertNotEqual(revised_pdf, original_pdf)
            self.assertEqual([row['id'] for row in store.expiring_quotes('2028-03-01', 0)],
                             [original_id, revised_id])
            self.assertEqual(store.expiring_quotes('2028-03-02', 0), [])
            self.assertEqual(store.projects(), original_projects)

    def test_permissions_stale_settings_and_calendar_errors(self):
        with self.connect() as store:
            bid = self.draft(store)
            for role in ('terrain', 'technical'):
                store.actor = role
                for operation in (lambda: store.quote_validity_days(), lambda: store.set_quote_validity_days(20),
                                  lambda: store.issue_quote_with_validity(bid, '2028-02-01', 30),
                                  lambda: store.quote_validity(bid, '2028-02-01', 10),
                                  lambda: store.expiring_quotes('2028-02-01', 10)):
                    with self.assertRaises(PermissionError):
                        operation()
            store.actor = 'manager'
            store.set_quote_validity_days(29)
            with self.assertRaisesRegex(ValueError, 'plazo'):
                store.issue_quote_with_validity(bid, '2028-02-01', 30)
            with self.assertRaisesRegex(ValueError, 'rango'):
                store.issue_quote_with_validity(bid, '9999-12-22', 29)
            for invalid in (True, 0, -2, 1.2):
                with self.assertRaises(ValueError):
                    store.set_quote_validity_days(invalid)
            with self.assertRaises(ValueError):
                store.expiring_quotes('2027-02-29', 0)
            self.assertEqual(store.budget(bid)['status'], 'En elaboración')

    def test_failed_snapshot_rolls_back_the_issue_and_issued_period_is_immutable(self):
        with self.connect() as store:
            bid = self.draft(store)
            original_event = store.event

            def fail_snapshot(event, **kwargs):
                if event == 'fijar vigencia de cotización':
                    raise RuntimeError('Falla sintética después de guardar la vigencia')
                return original_event(event, **kwargs)

            with patch.object(store, 'event', side_effect=fail_snapshot), self.assertRaises(RuntimeError):
                store.issue_quote_with_validity(bid, '2028-02-01', 30)
            self.assertEqual(store.budget(bid)['status'], 'En elaboración')
            self.assertEqual(store.quote_validity(bid, '2028-02-01', 7), {'status': 'sin_vigencia_registrada'})
            store.issue_quote_with_validity(bid, '2028-02-01', 30)
            for query in ('UPDATE budget_quote_validity SET days=10 WHERE budget_id=?',
                          'DELETE FROM budget_quote_validity WHERE budget_id=?'):
                with self.assertRaises((sqlite3.IntegrityError, ValueError)), store.db:
                    store.db.execute(query, (bid,))
            self.assertEqual(store.customer_document(bid)['validity']['days'], 30)


class SQLiteQuoteValidityTests(QuoteValidityCases, unittest.TestCase):
    def prepare_storage(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('DROP TABLE budget_quote_validity')
            connection.execute('DROP TABLE quote_validity_settings')

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaQuoteValidityTests(QuoteValidityCases, unittest.TestCase):
    def prepare_storage(self):
        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        self.config = self.new_database()
        migrate(self.path, self.config, self.root / 'migration.json')

    def new_database(self):
        import pymysql
        from test_database_cleanup import drop_created_database

        token = secrets.token_hex(8)
        config = dict(self.config, database='sefel_test_validity_' + token)
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        self.addCleanup(drop_created_database, config.copy(), 'validity', token)
        return config

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')

    def test_classified_quote_restores_totals_validity_and_pdf(self):
        from server_backup import backup as scheduled_backup

        with self.connect() as store:
            bid = self.draft(store)
            components = json.loads(store.lines(bid)[0]['breakdown'])
            for component in components:
                treatment = 'creditable_included' if component['category'] == 'Material' else 'full_cost'
                store.set_budget_component_tax(bid, component['id'], treatment)
                if component['category'] == 'Mano de obra':
                    store.set_budget_component_category(bid, component['id'], 'Ingeniería')
            expected = store.set_budget_sale_pricing(bid, '119000.00', '5000.00')
            self.assertGreater(float(expected['costs_by_category']['Ingeniería']), 0)
            store.issue_classified_with_validity(bid, '2026-12-18', 7)
            pdf = self.pdf(store, bid)
            text = ''.join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
            self.assertIn('COTIZACIÓN VÁLIDA POR 7 DÍAS', text)
            self.assertIn('119.000,00', text)
            self.assertIn('19.000,00', text)
            self.assertEqual(store.budget_sale_pricing(bid), expected)
        backup = scheduled_backup(self.config, self.root / 'classified-backup')
        target = self.new_database()
        migrate(backup, target, self.root / 'classified-restore.json')
        with closing(MariaStore(target, self.root / 'classified-restored-cache')) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.document_bytes(bid), pdf)
            self.assertEqual(restored.budget_sale_pricing(bid), expected)
            self.assertEqual(restored.customer_document(bid)['validity']['valid_until'], '2026-12-24')

    def test_restore_to_mariadb_preserves_revision_pdfs_totals_and_independent_validity(self):
        from server_backup import backup as scheduled_backup

        with self.connect() as store:
            original = self.draft(store)
            store.issue_quote_with_validity(original, '2028-02-01', 30)
            original_pdf = self.pdf(store, original)
            store.mark_sent(original)

            revision = store.create_budget_revision(original, '2028-02-21')
            line, = store.lines(revision)
            store.update_revision_quantity(revision, line['id'], '3')
            store.set_quote_validity_days(8)
            store.issue_quote_with_validity(revision, '2028-02-21', 8)
            revision_pdf = self.pdf(store, revision)
            issued = (original, revision)
            totals = {bid: store.total(bid) for bid in issued}
            family = store.budget_revision_history(revision)
            projects = store.projects()
            self.assertNotEqual(totals[original], totals[revision])
            self.assertNotEqual(original_pdf, revision_pdf)
        backup = scheduled_backup(self.config, self.root / 'scheduled')
        target = self.new_database()
        migrate(backup, target, self.root / 'restore.json')
        with closing(MariaStore(target, self.root / 'restored-cache')) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.budget_revision_history(revision), family)
            self.assertEqual(restored.projects(), projects)
            self.assertEqual({bid: restored.total(bid) for bid in issued}, totals)
            self.assertEqual(restored.document_bytes(original), original_pdf)
            self.assertEqual(restored.document_bytes(revision), revision_pdf)
            self.assertEqual(restored.document_bytes(self.original), self.original_pdf)
            self.assertEqual(restored.quote_validity(self.original, '2028-02-29', 1),
                             {'status': 'sin_vigencia_registrada'})
            original_period = restored.quote_validity(original, '2028-02-29', 1)
            revision_period = restored.quote_validity(revision, '2028-02-29', 1)
            self.assertEqual((original_period['valid_until'], original_period['status']), ('2028-03-01', 'vence_pronto'))
            self.assertEqual((revision_period['valid_until'], revision_period['status']), ('2028-02-28', 'vencida'))

    def test_http_validity_reads_with_mariadb_and_roles(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        from workers import password_material
        password = 'synthetic-password-2026'
        with self.connect() as store:
            bid = self.draft(store)
            store.issue_quote_with_validity(bid, '2028-02-01', 30)
            with patch('core.ITERATIONS', 1000):
                salt, digest, iterations = password_material(password)
            with store.db:
                store.db.execute("UPDATE users SET salt=?,digest=?,iterations=? WHERE name IN ('manager','terrain','technical')", (salt, digest, iterations))
        app = create_app(self.path, self.root / 'state.sqlite3', store_factory=self.open_store, trusted_hosts=('testserver',))
        with TestClient(app) as client:
            for account in ('manager', 'terrain', 'technical'):
                login = client.post('/v1/login', json={'name': account, 'password': password})
                self.assertEqual(login.status_code, 200)
                headers = {'Authorization': 'Bearer ' + login.json()['token']}
                response = client.post('/v1/call', headers=headers, json={'method':'quote_validity','args':[bid, '2028-02-20', 10]})
                self.assertEqual(response.status_code, 200 if account == 'manager' else 403)
                if account == 'manager': self.assertEqual(response.json()['status'], 'vence_pronto')

    def test_reapply_migration_and_restore_period_and_two_pdf_documents(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE budget_quote_validity')
            store.db.execute('DROP TABLE quote_validity_settings')
            script = Path(__file__).resolve().parents[2] / 'database' / '008_quote_validity.sql'
            statements = [statement for statement in script.read_text(encoding='utf-8').split(';') if statement.strip()]
            for statement in statements:
                store.db.execute(statement)
            store.set_quote_validity_days(12)
            bid = self.draft(store)
            store.issue_quote_with_validity(bid, '2028-02-01', 12)
            pdf = self.pdf(store, bid)
            for statement in statements:
                store.db.execute(statement)
            backup = self.root / 'backup.sqlite3'
            store.backup(backup)
        with closing(Store(backup)) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.quote_validity_days(), 12)
            self.assertEqual(restored.customer_document(bid)['validity']['valid_until'], '2028-02-12')
            self.assertEqual(restored.document_bytes(bid), pdf)
            self.assertEqual(restored.document_bytes(self.original), self.original_pdf)
