import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import Store


class CatalogDeletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite')
        with patch('core.ITERATIONS', 1000):
            self.store.create_admin('editor', 'testing-password-2026')
        self.store.login('editor', 'testing-password-2026')

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_unused_records_are_deleted(self):
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '1')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm', create_apu=False)
        apu = self.store.save_apu('A1', 'APU libre', 'm')
        for catalog, record in [('resources', resource), ('items', item), ('apu_catalog', apu)]:
            self.assertEqual(self.store.remove_catalog_record(catalog, record),
                             {'deleted': True, 'deactivated': False})
            self.assertIsNone(self.store.db.execute(f'SELECT id FROM {catalog} WHERE id=?', (record,)).fetchone())

    def test_referenced_records_are_retained_and_deactivated(self):
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '1')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        self.store.set_component(item, resource, '2')
        apu = self.store.item_apus(item)[0]['id']
        for catalog, record in [('resources', resource), ('items', item), ('apu_catalog', apu)]:
            self.assertEqual(self.store.remove_catalog_record(catalog, record),
                             {'deleted': False, 'deactivated': True})
            row = self.store.db.execute(f'SELECT active FROM {catalog} WHERE id=?', (record,)).fetchone()
            self.assertEqual(row['active'], 0)
        self.assertEqual(len(self.store.breakdown(item)), 1)

    def test_rejects_unknown_catalog_and_missing_record(self):
        for catalog, record in [('users', 1), ('items', 0), ('resources', 999)]:
            with self.assertRaises(ValueError):
                self.store.remove_catalog_record(catalog, record)

    def test_issued_document_and_amount_survive_deactivation(self):
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '10')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        self.store.set_component(item, resource, '2')
        budget = self.store.save_budget('B1', '2026-12-18', 'Proyecto', 'Cliente')
        self.store.add_line(budget, item, '3')
        self.store.issue(budget)
        original = self.store.document_bytes(budget, b'%PDF-synthetic')
        total = self.store.total(budget)
        self.assertFalse(self.store.remove_catalog_record('resources', resource)['deleted'])
        self.assertFalse(self.store.remove_catalog_record('items', item)['deleted'])
        self.assertEqual(self.store.document_bytes(budget), original)
        self.assertEqual(self.store.total(budget), total)

    def test_backend_checks_dependencies_even_without_sqlite_foreign_keys(self):
        if not isinstance(self.store.db, sqlite3.Connection):
            self.skipTest('Ensayo específico de SQLite')
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '1')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        self.store.set_component(item, resource, '2')
        self.store.db.execute('PRAGMA foreign_keys=OFF')
        try:
            self.assertEqual(self.store.remove_catalog_record('resources', resource),
                             {'deleted': False, 'deactivated': True})
            self.assertEqual(len(self.store.breakdown(item)), 1)
        finally:
            self.store.db.execute('PRAGMA foreign_keys=ON')

    def test_detached_historical_snapshot_is_preserved(self):
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '10')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        apu = self.store.item_apus(item)[0]['id']
        self.store.set_component(item, resource, '2')
        budget = self.store.save_budget('B1', '2026-12-18', 'Proyecto', 'Cliente')
        self.store.add_line(budget, item, '3')
        self.store.issue(budget)
        pdf = self.store.document_bytes(budget, b'%PDF-synthetic')
        self.store.remove_apu_component(apu, resource)
        self.store.unlink_apu(item, apu)
        self.assertFalse(self.store.remove_catalog_record('resources', resource)['deleted'])
        self.assertFalse(self.store.remove_catalog_record('apu_catalog', apu)['deleted'])
        self.assertEqual(self.store.document_bytes(budget), pdf)
        self.assertEqual(self.store.total(budget), 60)

    def test_uncertain_historical_identity_fails_closed(self):
        used = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '10')
        other = self.store.save_resource('R2', 'Otro', 'Material', 'kg', '1')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        self.store.set_component(item, used, '2')
        budget = self.store.save_budget('B1', '2026-12-18', 'Proyecto', 'Cliente')
        self.store.add_line(budget, item, '3')
        with self.store.db:
            self.store.db.execute('UPDATE budget_lines SET breakdown=? WHERE budget_id=?', ('[{}]', budget))
        self.assertFalse(self.store.remove_catalog_record('resources', other)['deleted'])
        empty = self.store.save_resource('R3', 'Recurso sin referencias', 'Material', 'kg', '1')
        with self.store.db:
            self.store.db.execute('UPDATE budget_lines SET breakdown=? WHERE budget_id=?', ('[]', budget))
        self.assertFalse(self.store.remove_catalog_record('resources', empty)['deleted'])
        unlinked = self.store.save_apu('A2', 'APU sin vínculos', 'm')
        self.assertFalse(self.store.remove_catalog_record('apu_catalog', unlinked)['deleted'])

    def test_finds_snapshot_reference_after_first_page(self):
        target = self.store.save_resource('R1', 'Objetivo', 'Material', 'kg', '1')
        other = self.store.save_resource('R2', 'Otro', 'Material', 'kg', '1')
        budget = self.store.save_budget('B1', '2026-12-18', 'Proyecto', 'Cliente')
        with self.store.db:
            for index in range(129):
                item = self.store.db.execute(
                    'INSERT INTO items(code,name,description,unit,active) VALUES(?,?,?,?,?)',
                    (f'I-{index}', 'Partida', 'Descripción', 'm', 1)).lastrowid
                snapshot = json.dumps([{'id': target if index == 128 else other}])
                self.store.db.execute(
                    'INSERT INTO budget_lines(budget_id,item_id,code,name,unit,quantity,unit_price,breakdown) '
                    'VALUES(?,?,?,?,?,?,?,?)', (budget, item, f'I-{index}', 'Partida', 'm', '1', '1', snapshot))
        self.assertEqual(self.store.remove_catalog_record('resources', target),
                         {'deleted': False, 'deactivated': True})

@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaCatalogDeletionTests(CatalogDeletionTests):
    def setUp(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate
        from test_database_cleanup import drop_created_database

        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        source = root / 'source.sqlite'
        initial = Store(source)
        with patch('core.ITERATIONS', 1000):
            initial.create_admin('editor', 'testing-password-2026')
        initial.close()
        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        if config.get('host') != '127.0.0.1' or not config['database'].startswith('sefel_test_'):
            raise ValueError('Se requiere MariaDB de prueba local.')
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_concurrency_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        try:
            with connection.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
        finally:
            connection.close()
        self.addCleanup(drop_created_database, config.copy(), 'concurrency', token)
        migrate(source, config, root / 'migration.json')
        self.store = MariaStore(config, root / 'cache.sqlite')
        self.store.login('editor', 'testing-password-2026')


if __name__ == '__main__':
    unittest.main()
