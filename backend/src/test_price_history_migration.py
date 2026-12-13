import json
import os
import secrets
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core import Store
from maria_store import Connection, MariaStore, protection_triggers, schema_from_sqlite
from migrate_to_maria import migrate
from server_backup import backup


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class PriceHistoryMigrationTests(unittest.TestCase):
    def test_schema_six_upgrade_preserves_catalog_and_restores_price_history(self):
        import pymysql

        base = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(base['host'], '127.0.0.1')
        self.assertTrue(base['database'].startswith('sefel_test_'))
        source_token = secrets.token_hex(7)
        restore_token = secrets.token_hex(7)
        source = {**base, 'database': 'sefel_test_price_old_' + source_token}
        restore = {**base, 'database': 'sefel_test_price_restore_' + restore_token}
        with closing(pymysql.connect(host=base['host'], port=base['port'], user=base['user'],
                                     password=base['password'], autocommit=True)) as admin:
            with admin.cursor() as cursor:
                from test_database_cleanup import drop_created_database
                for config, prefix, token in ((source, 'price_old', source_token), (restore, 'price_restore', restore_token)):
                    cursor.execute('CREATE DATABASE `' + config['database'] + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
                    self.addCleanup(drop_created_database, config.copy(), prefix, token)
        sql_path = Path(__file__).resolve().parents[2] / 'database' / '003_price_reference_history.sql'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(Store(root / 'reference.sqlite3')) as reference, closing(Connection(source)) as db:
                for statement in schema_from_sqlite(reference.db):
                    if statement.split('`')[1] != 'price_reference_history':
                        db.execute(statement)
                for statement in protection_triggers():
                    db.execute(statement)
                db.execute('CREATE TABLE sefel_metadata(schema_version BIGINT PRIMARY KEY)')
                db.execute('INSERT INTO sefel_metadata VALUES (6)')
            password = secrets.token_urlsafe(24)
            with closing(MariaStore(source, root / 'cache-before')) as store:
                store.create_admin('price_owner', password)
                store.login('price_owner', password)
                rid = store.save_resource(None, 'Arena de ensayo', 'Material', 'kg', '90')
                item = store.save_item(None, 'Partida de ensayo', 'Inmutable', 'm²')
                store.set_component(item, rid, '1')
                bid = store.save_budget(None, '2026-12-03', 'Obra ficticia', 'Cliente ficticio')
                store.add_line(bid, item, '1')
                store.issue(bid)
                issued = store.customer_document(bid)
                self.assertFalse(store.db.execute("SHOW TABLES LIKE 'price_reference_history'").fetchone())
            ddl = sql_path.read_text(encoding='utf-8')
            with closing(MariaStore(source, root / 'cache-after')) as store:
                store.db.execute(ddl)
                store.login('price_owner', password)
                store.record_price_reference(rid, 'Muestra', 'producto', 'sku',
                                             'https://www.sodimac.cl/sodimac-cl/lista/CATG10753/Materiales-de-Obra-Gruesa',
                                             '25', 'kg', 2590)
                rows = store.price_references(rid)
                store.db.execute(ddl)
                self.assertEqual(store.price_references(rid), rows)
                self.assertEqual(store.customer_document(bid), issued)
                self.assertEqual(store.resources()[0]['price'], '90')
            snapshot = backup(source, root / 'backups')
            report = migrate(snapshot, restore, root / 'restore.json')
            self.assertEqual(report['tables']['price_reference_history']['count'], 1)
            with closing(MariaStore(restore, root / 'cache-restored')) as store:
                store.login('price_owner', password)
                self.assertEqual(store.price_references(rid), rows)
                self.assertEqual(store.customer_document(bid), issued)
