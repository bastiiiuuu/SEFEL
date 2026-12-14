import json
import os
import secrets
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

import pymysql

from core import Store
from documents import build_pdf
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from server_backup import backup


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaUnitPriceTests(unittest.TestCase):
    def test_upgrade_and_restore_preserve_exact_unit_cost_and_issued_documents(self):
        base = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(base['host'], '127.0.0.1')
        self.assertTrue(base['database'].startswith('sefel_test_'))

        def isolated_schema():
            token = secrets.token_hex(8)
            config = dict(base, database='sefel_test_unit_price_' + token)
            with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                         password=config['password'], autocommit=True)) as admin, admin.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE `{config['database']}`")
            from test_database_cleanup import drop_created_database
            self.addCleanup(drop_created_database, config.copy(), 'unit_price', token)
            return config

        sql = Path(__file__).resolve().parents[2] / 'database/012_budget_unit_price_exact.sql'
        migration = sql.read_text(encoding='utf-8').split('//')[1].strip()
        password = secrets.token_urlsafe(20)
        price, consumption, factor, quantity = '999999999.9999', '999999999.999999', '999999999.999999', '1000000000'
        with localcontext(prec=80):
            unit_cost = Decimal(price) * Decimal(consumption) * Decimal(factor)
            expected_total = (unit_cost * Decimal(quantity)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', password)
                store.login('fixture_owner', password)
                item = store.save_item(None, 'Partida de ensayo', 'Costo compuesto', 'u')
                apu = store.item_apus(item)[0]['id']
                resource = store.save_resource(None, 'Recurso de ensayo', 'Material', 'u', '2.50')
                store.set_apu_component(apu, resource, '1')
                historical = store.save_budget(None, '2026-12-03', 'Emitido anterior', 'Cliente de ensayo')
                store.add_line(historical, item, '2')
                store.issue(historical)
                historical_pdf = store.document_bytes(historical, build_pdf(store.customer_document(historical)))
                store.save_resource('RES-001', 'Recurso de ensayo', 'Material', 'u', price, rid=resource)
                store.set_apu_component(apu, resource, consumption)
                store.link_apu(item, apu, factor)
                budget = store.save_budget(None, '2026-12-04', 'Nuevo emitido', 'Cliente de ensayo')

            config = isolated_schema()
            migrate(source, config, root / 'initial.json')
            with closing(Connection(config)) as db:
                db.execute(migration)  # Reapplying on a clean provision is a no-op.
                db.execute("""ALTER TABLE budget_lines DROP CONSTRAINT chk_budget_lines_unit_price_exact,
                    ADD CONSTRAINT old_price_check CHECK (unit_price REGEXP '^[0-9]+([.][0-9]+)?$'
                        AND CAST(unit_price AS DECIMAL(30,8))>=0)""")
            with closing(MariaStore(config, root / 'cache')) as store:
                store.login('fixture_owner', password)
                with self.assertRaises(pymysql.DataError) as rejected:
                    store.add_line(budget, item, quantity)
                self.assertEqual(rejected.exception.args[0], 1264)
                self.assertEqual(store.lines(budget), [])
            with closing(Connection(config)) as db:
                db.execute(migration)
                db.execute(migration)

            with closing(MariaStore(config, root / 'cache')) as store:
                store.login('fixture_owner', password)
                store.add_line(budget, item, quantity)
                self.assertEqual(store.lines(budget)[0]['unit_price'], format(unit_cost, 'f'))
                with self.assertRaises(pymysql.OperationalError) as rejected:
                    store.db.execute('UPDATE budget_lines SET unit_price=? WHERE budget_id=?', ('-1', budget))
                self.assertEqual(rejected.exception.args[0], 4025)
                store.issue(budget)
                self.assertEqual(store.total(budget), expected_total)
                self.assertEqual(store.total(historical), Decimal('5.00'))
                new_pdf = store.document_bytes(budget, build_pdf(store.customer_document(budget)))

            restored = isolated_schema()
            migrate(backup(config, root / 'scheduled'), restored, root / 'restored.json')
            with closing(MariaStore(restored, root / 'restored-cache')) as store:
                store.login('fixture_owner', password)
                self.assertEqual(store.total(budget), expected_total)
                self.assertEqual(store.lines(budget)[0]['unit_price'], format(unit_cost, 'f'))
                self.assertEqual(store.document_bytes(budget), new_pdf)
                self.assertEqual(store.document_bytes(historical), historical_pdf)
