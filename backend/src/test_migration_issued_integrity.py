import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pymysql

from budget_sale_pricing import SALE_COLUMNS
from core import Store
from documents import build_pdf
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from provision_maria import provision


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MigrationIssuedIntegrityTests(unittest.TestCase):
    def empty_database(self):
        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_issued_restore_' + token
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}`")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'issued_restore', token)

        return config

    def test_sale_migration_is_additive_and_restores_archived_bytes_and_new_prices(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source = root / 'legacy.sqlite3'
        with closing(Store(source)) as store:
            store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
            store.actor = 'fixture_owner'
            store.seed_demo()
            archived = store.save_budget(None, '2026-12-20', 'Cerrado', 'Cliente sintético')
            store.add_line(archived, store.items()[0]['id'], '1')
            store.issue(archived)
            original_pdf = store.document_bytes(archived, b'%PDF-emision-historica-sintetica')
            with store.db:
                for column in SALE_COLUMNS:
                    store.db.execute(f'ALTER TABLE budgets DROP COLUMN {column}')

        config = self.empty_database()
        migrate(source, config, root / 'legacy-restore.json')
        sql = Path(__file__).resolve().parents[2] / 'database' / '018_budget_sale_pricing.sql'
        with closing(Connection(config)) as db:
            for column in SALE_COLUMNS:
                db.execute(f'ALTER TABLE budgets DROP COLUMN {column}').close()
            for _ in range(2):
                db.execute(sql.read_text(encoding='utf-8')).close()
            self.assertEqual(db.execute("SELECT COUNT(*) AS total FROM information_schema.TRIGGERS WHERE "
                                        "TRIGGER_SCHEMA=DATABASE() AND TRIGGER_NAME='protect_budgets_update'").fetchone()['total'], 1)

        upgraded_snapshot = root / 'upgraded.sqlite3'
        with closing(MariaStore(config, root / 'cache')) as store:
            store.actor = 'fixture_owner'
            self.assertIsNone(store.budget_sale_pricing(archived))
            self.assertEqual(store.document_bytes(archived), original_pdf)
            new = store.save_budget(None, '2026-12-20', 'Nueva cotización', 'Cliente sintético')
            store.add_line(new, store.items()[0]['id'], '1')
            pricing = store.set_budget_sale_pricing(new, '30000.01', '1000.25')
            store.issue(new)
            self.assertEqual(store.budget_sale_pricing(new), pricing)
            store._export_snapshot(upgraded_snapshot)

        restored = self.empty_database()
        migrate(upgraded_snapshot, restored, root / 'upgraded-restore.json')
        with closing(MariaStore(restored, root / 'cache')) as store:
            store.actor = 'fixture_owner'
            self.assertEqual(store.document_bytes(archived), original_pdf)
            self.assertEqual(store.budget_sale_pricing(new), pricing)

    def test_restore_checks_budget_families_before_creating_target_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'familia.sqlite3'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
                store.actor = 'fixture_owner'
                store.seed_demo()
                iid = store.items()[0]['id']
                budgets = []
                for name in ('Otra familia', 'Original de ensayo'):
                    bid = store.save_budget(None, '2026-12-04', name, 'Cliente sintético')
                    store.add_line(bid, iid, '2')
                    store.issue(bid)
                    store.document_bytes(bid, b'%PDF-original-sintetico')
                    budgets.append(bid)
                unrelated, original = budgets
                revised = store.create_budget_revision(original, '2026-12-04')
                store.issue(revised)
                revised_pdf = store.document_bytes(revised, b'%PDF-revision-sintetica')
                store.mark_sent(original)
                draft_parent = store.save_budget(None, '2026-12-04', 'Padre en borrador')
                draft_child = store.save_budget(None, '2026-12-04', 'Posible revisión')

            add_revision = 'INSERT INTO budget_revisions VALUES(?,?,?,?,?)'
            cases = (
                ('wrong-root', 'linaje', add_revision,
                 (draft_child, original, unrelated, '2026-12-04', 'fixture_owner')),
                ('draft-parent', 'linaje', add_revision,
                 (draft_child, draft_parent, draft_parent, '2026-12-04', 'fixture_owner')),
                ('duplicate-project', 'más de un proyecto',
                 'INSERT INTO projects(budget_id,state,updated_at) VALUES(?,?,?)',
                 (revised, 'Enviado a cliente', '2026-12-04')),
                ('incompatible-project-state', 'estado .*presupuesto base',
                 "UPDATE projects SET state='Sin presupuesto' WHERE budget_id=?", (original,)),
            )
            for name, pattern, statement, values in cases:
                with self.subTest(case=name):
                    invalid_path = root / f'{name}.sqlite3'
                    invalid_path.write_bytes(source.read_bytes())
                    with closing(sqlite3.connect(invalid_path)) as invalid, invalid:
                        invalid.execute(statement, values)
                    expected = invalid_path.read_bytes()
                    target = self.empty_database()
                    report_path = root / f'{name}.json'
                    with self.assertRaisesRegex(ValueError, pattern):
                        migrate(invalid_path, target, report_path)
                    self.assertFalse(report_path.exists())
                    self.assertFalse(list(root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                    self.assertEqual(invalid_path.read_bytes(), expected)
                    with closing(Connection(target)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())

            restored = self.empty_database()
            migrate(source, restored, root / 'restore.json')
            with closing(MariaStore(restored, root / 'cache')) as store:
                store.actor = 'fixture_owner'
                self.assertEqual([row['id'] for row in store.budget_revision_history(revised)], [original, revised])
                self.assertEqual([row['budget_id'] for row in store.projects()], [original])
                self.assertEqual(store.document_bytes(revised), revised_pdf)

    def test_restore_validates_quote_periods_and_configured_days_before_creating_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'vigencia.sqlite3'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
                store.actor = 'fixture_owner'
                store.seed_demo()
                store.set_quote_validity_days(3)
                issued = store.save_budget(None, '2028-02-28', 'Proyecto emitido', 'Cliente sintético')
                draft = store.save_budget(None, '2028-02-28', 'Proyecto en borrador')
                store.add_line(issued, store.items()[0]['id'], '2')
                store.issue_quote_with_validity(issued, '2028-02-28', 3)
                pdf = store.document_bytes(issued, build_pdf(store.customer_document(issued)))

            cases = (
                ('plazo-distinto', 'período de vigencia',
                 "UPDATE budget_quote_validity SET valid_until='2028-03-02'", ()),
                ('fecha-inexistente', 'período de vigencia',
                 "UPDATE budget_quote_validity SET valid_until='2028-02-30'", ()),
                ('borrador', 'período de vigencia',
                 'INSERT INTO budget_quote_validity VALUES(?,?,?,?)', (draft, 3, '2028-02-28', '2028-03-01')),
                ('configuracion', 'configuración de vigencia',
                 'UPDATE quote_validity_settings SET days=4000000', ()),
            )
            for name, pattern, statement, values in cases:
                with self.subTest(case=name):
                    config = self.empty_database()
                    report = root / f'{name}.json'
                    invalid_path = root / f'{name}.sqlite3'
                    invalid_path.write_bytes(source.read_bytes())
                    with closing(sqlite3.connect(invalid_path)) as invalid, invalid:
                        invalid.execute('DROP TRIGGER keep_budget_validity_update')
                        invalid.execute(statement, values)
                    with self.assertRaisesRegex(ValueError, pattern):
                        migrate(invalid_path, config, report)
                    self.assertFalse(report.exists())
                    self.assertFalse(list(root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                    with closing(Connection(config)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())

            config = self.empty_database()
            migrate(source, config, root / 'restore.json')
            with closing(MariaStore(config, root / 'cache')) as store:
                store.actor = 'fixture_owner'
                self.assertEqual(store.quote_validity_days(), 3)
                self.assertEqual(store.quote_validity(issued, '2028-03-01', 0)['days_remaining'], 0)
                self.assertEqual(store.quote_validity(draft, '2028-03-01', 0), {'status': 'sin_vigencia_registrada'})
                self.assertEqual(store.document_bytes(issued), pdf)

    def test_restore_rejects_pdf_or_project_for_a_draft_and_oversized_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'familia-valida.sqlite3'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
                store.actor = 'fixture_owner'
                store.seed_demo()
                original = store.save_budget(None, '2026-12-04', 'Proyecto de ensayo', 'Cliente sintético')
                store.add_line(original, store.items()[0]['id'], '2')
                store.issue(original)
                pdf = store.document_bytes(original, build_pdf(store.customer_document(original)))
                draft = store.create_budget_revision(original, '2026-12-05')
                store.mark_sent(original)

            oversized = b'%PDF-' + b' ' * 20_000_000
            cases = (
                ('draft-pdf', 'PDF asociado a un borrador', 'INSERT INTO customer_documents VALUES(?,?,?,?)',
                 (draft, pdf, hashlib.sha256(pdf).hexdigest(), '2026-12-05')),
                ('draft-project', 'proyecto asociado a un borrador',
                 'INSERT INTO projects(budget_id,state,updated_at) VALUES(?,?,?)',
                 (draft, 'Enviado a cliente', '2026-12-05')),
                ('oversized-pdf', 'PDF con huella inválida', "INSERT INTO customer_documents VALUES(?,?,?,?)",
                 (original, oversized, hashlib.sha256(oversized).hexdigest(), '2026-12-05')),
            )
            for name, error, statement, values in cases:
                with self.subTest(case=name):
                    path = root / f'{name}.sqlite3'
                    path.write_bytes(source.read_bytes())
                    with closing(sqlite3.connect(path)) as invalid, invalid:
                        if name == 'oversized-pdf':
                            invalid.execute('DROP TRIGGER keep_customer_pdf_delete')
                            invalid.execute('DELETE FROM customer_documents WHERE budget_id=?', (original,))
                        elif name == 'draft-project':
                            invalid.execute('DELETE FROM projects WHERE budget_id=?', (original,))
                        invalid.execute(statement, values)
                    report = root / f'{name}.json'
                    target = self.empty_database()
                    with self.assertRaisesRegex(ValueError, error):
                        migrate(path, target, report)
                    self.assertFalse(report.exists())
                    self.assertFalse(list(root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                    with closing(Connection(target)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())

            target = self.empty_database()
            report = root / 'packet-limited.json'
            runtime = root / 'runtime-limited.json'
            new_database = 'sefel_test_pdf_' + secrets.token_hex(5)
            with patch.object(Connection, 'max_packet_bytes', return_value=len(pdf)):
                with self.assertRaisesRegex(ValueError, 'max_allowed_packet'):
                    migrate(source, target, report)
                with self.assertRaisesRegex(ValueError, 'max_allowed_packet'):
                    provision(source, target, new_database, runtime, report)
            self.assertFalse(report.exists())
            self.assertFalse(runtime.exists())
            self.assertFalse(list(root.glob('familia-valida-antes-mariadb-*.sqlite3')))
            with closing(Connection(target)) as db:
                self.assertFalse(db.execute('SHOW TABLES').fetchall())
                self.assertIsNone(db.execute(
                    'SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=?', (new_database,),
                ).fetchone())

            migrate(source, target, root / 'restore-valid.json')
            with closing(MariaStore(target, root / 'cache')) as store:
                store.actor = 'fixture_owner'
                self.assertEqual(store.document_bytes(original), pdf)
                self.assertEqual([project['budget_id'] for project in store.projects()], [original])
                self.assertEqual([row['id'] for row in store.budget_revision_history(original)], [original, draft])

    def test_restore_checks_issued_records_before_creating_target_tables(self):
        config = self.empty_database()
        password = secrets.token_urlsafe(20)

        def seed(store):
            store.initialize_owner('fixture_owner', password)
            store.login('fixture_owner', password)
            store.seed_demo()

        def add_budget(store):
            bid = store.save_budget(None, '2026-12-04', 'Proyecto de ensayo', 'Cliente de ensayo')
            store.add_line(bid, store.items()[0]['id'], '2')
            return bid

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / 'restore.json'
            cases = {'checksum': 'PDF con huella inválida', 'missing': 'sin partidas o subtotales',
                     'invalid': 'subtotal congelado inválido'}
            for scenario, message in cases.items():
                with self.subTest(scenario=scenario):
                    source = root / f'{scenario}.sqlite3'
                    with closing(Store(source)) as store:
                        seed(store)
                        bid = add_budget(store)
                        if scenario == 'checksum':
                            store.issue(bid)
                            pdf = build_pdf(store.customer_document(bid))
                            incorrect = hashlib.sha256(b'fixture-checksum').hexdigest()
                            with store.db:
                                store.db.execute('INSERT INTO customer_documents VALUES(?,?,?,?)',
                                                 (bid, pdf, incorrect, '2026-12-04'))
                        else:
                            if scenario == 'invalid':
                                line_id = store.lines(bid)[0]['id']
                                with store.db:
                                    store.db.execute('INSERT INTO issued_totals VALUES(?,?)', (line_id, 'NaN'))
                            with store.db:
                                store.db.execute("UPDATE budgets SET status='Emitido' WHERE id=?", (bid,))

                    original = source.read_bytes()
                    with self.assertRaisesRegex(ValueError, message):
                        migrate(source, config, report)
                    self.assertFalse(report.exists())
                    self.assertEqual(source.read_bytes(), original)
                    with closing(Connection(config)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())

            source = root / 'valid.sqlite3'
            with closing(Store(source)) as store:
                seed(store)
                complete = add_budget(store)
                awaiting_pdf = add_budget(store)
                for budget in (complete, awaiting_pdf):
                    store.issue(budget)
                pdf = store.document_bytes(complete, build_pdf(store.customer_document(complete)))
                total = store.total(complete)
            result = migrate(source, config, report)
            self.assertEqual(result['status'], 'IMPORTED_VERIFIED_NOT_CUTOVER')
            with closing(MariaStore(config, root / 'cache')) as store:
                store.login('fixture_owner', password)
                self.assertEqual(store.total(complete), total)
                self.assertEqual(store.document_bytes(complete), pdf)
                self.assertIsNone(store.document_bytes(awaiting_pdf))
