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
        for catalog, record in [('resources', resource), ('items', item)]:
            self.assertEqual(self.store.remove_catalog_record(catalog, record),
                             {'deleted': True, 'deactivated': False})
            self.assertIsNone(self.store.db.execute(f'SELECT id FROM {catalog} WHERE id=?', (record,)).fetchone())

    def test_referenced_records_are_retained_and_deactivated(self):
        resource = self.store.save_resource('R1', 'Recurso', 'Material', 'kg', '1')
        item = self.store.save_item('I1', 'Partida', 'Descripción', 'm')
        self.store.set_component(item, resource, '2')
        for catalog, record in [('resources', resource), ('items', item)]:
            self.assertEqual(self.store.remove_catalog_record(catalog, record),
                             {'deleted': False, 'deactivated': True})
            row = self.store.db.execute(f'SELECT active FROM {catalog} WHERE id=?', (record,)).fetchone()
            self.assertEqual(row['active'], 0)
        self.assertEqual(len(self.store.breakdown(item)), 1)

    def test_rejects_unknown_catalog_and_missing_record(self):
        for catalog, record in [('users', 1), ('items', 0), ('resources', 999)]:
            with self.assertRaises(ValueError):
                self.store.remove_catalog_record(catalog, record)


if __name__ == '__main__':
    unittest.main()
