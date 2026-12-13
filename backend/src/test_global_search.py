"""Búsqueda global: límites, autorización y privacidad por proyecto."""
import os
import unittest
import test_project_log as fixtures

class SearchCases:
    setUp = fixtures.ProjectLogCases.setUp

    def test_role_and_project_scope(self):
        store = self.store
        assigned, other = self.projects
        store.save_contact('Cliente', 'CLI-SEARCH', 'Contacto reservado')
        store.save_contact('Proveedor', 'PRO-SEARCH', 'Contacto proveedor')
        with store.db:
            store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (assigned, 'site'))
        store.actor = 'site'
        rows = store.global_search('LOG')
        self.assertTrue(any(row['kind'] == 'project' and row['id'] == assigned and row['code'] == f'OBR-{assigned:06d}' for row in rows))
        self.assertFalse(any(row['kind'] == 'project' and row['id'] == other for row in rows))
        self.assertEqual(store.global_search(f'OBR-{assigned:06d}')[0]['id'], assigned)
        self.assertEqual(store.global_search(f'OBR-{other:06d}'), [])
        self.assertFalse(any(row['kind'] == 'budget' for row in rows))
        contacts = store.global_search('Contacto')
        self.assertFalse(any(row['kind'] == 'contact' for row in contacts))
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (assigned, 'site'))
        self.assertFalse(any(row['kind'] == 'project' for row in store.global_search('LOG')))
        store.actor = 'technical'
        with self.assertRaises(PermissionError): store.global_search('LOG')
        store.actor = 'manager'
        self.assertTrue(any(row['kind'] == 'budget' for row in store.global_search('LOG')))
        store.save_resource('SRC-XSS', '<script>alert(1)</script>', 'Material', 'kg', '1')
        self.assertEqual(store.global_search('<script>')[0]['name'], '<script>alert(1)</script>')

    def test_literal_search_validation_and_limits(self):
        store = self.store
        for term in ("' OR 1=1 --", '%_', 'xx; DROP TABLE users'):
            self.assertEqual(store.global_search(term), [])
        for value in ('a', '', 'x' * 101, 'ab\x00', None):
            with self.subTest(value=value), self.assertRaises(ValueError): store.global_search(value)
        for index in range(30):
            store.save_resource(f'SRC-{index:03}', f'Insumo coincidente {index}', 'Material', 'kg', '1')
        rows = store.global_search('coincidente')
        self.assertLessEqual(len(rows), 20)
        self.assertTrue(all(set(row) == {'kind', 'id', 'code', 'name'} for row in rows))
        self.assertTrue(all(isinstance(row['id'], int) for row in rows))

class SQLiteSearchTests(SearchCases, unittest.TestCase):
    open_store = fixtures.SQLiteProjectLogTests.open_store

@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaSearchTests(SearchCases, unittest.TestCase):
    new_database = fixtures.MariaProjectLogTests.new_database
    open_store = fixtures.MariaProjectLogTests.open_store
