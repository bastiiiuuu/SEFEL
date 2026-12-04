import hashlib
import json
import os
import secrets
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import pymysql

from core import Store
from documents import build_pdf
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MigrationIssuedIntegrityTests(unittest.TestCase):
    def test_restore_checks_issued_records_before_creating_target_tables(self):
        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        config['database'] = 'sefel_test_issued_restore_' + secrets.token_hex(6)
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}`")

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
