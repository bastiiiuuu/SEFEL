import io
import json
import os
import re
import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook

from core import Store
from migrate_to_maria import migrate
from resource_import import HEADERS, MAX_BYTES, MAX_ROWS, read_resource_rows, resource_template


class ResourceImportTests(unittest.TestCase):
    def test_csv_normalizes_fields_and_identifies_physical_rows(self):
        source = ('Nombre;Categoría;Unidad;Precio\n'
                  ' Cemento ; material ; kg ; 15,20 \n'
                  '\n'
                  'cemento;Material;KG;15.2\n'
                  'Arena;Material;m3;1.000,20\n').encode('utf-8-sig')
        report = read_resource_rows(source, 'csv')
        self.assertEqual(report['rows'], [
            {'row': 2, 'name': 'Cemento', 'category': 'Material', 'unit': 'kg', 'price': '15.2'},
        ])
        self.assertEqual([error['row'] for error in report['errors']], [4, 5])
        self.assertIn('fila 2', report['errors'][0]['message'])

    def test_quoted_comma_csv(self):
        source = ('"nombre","categoría","unidad","precio"\n'
                  '"Arena, fina","Material","m3","10,50"\n').encode()
        report = read_resource_rows(source, 'csv')
        self.assertEqual(report['rows'][0]['name'], 'Arena, fina')
        self.assertEqual(report['rows'][0]['price'], '10.5')
        self.assertEqual(report['errors'], [])

    def test_excel_preserves_row_numbers_and_rejects_formulas(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(HEADERS)
        sheet.append(('Arena', 'Material', 'm3', 12.5))
        sheet.append((None,) * len(HEADERS))
        sheet.append(('Piedra', 'Material', 'm3', '=40/2'))
        source = io.BytesIO()
        workbook.save(source)
        report = read_resource_rows(source.getvalue(), 'xlsx')
        self.assertEqual(report['rows'][0]['price'], '12.5')
        self.assertEqual(report['errors'][0]['row'], 4)
        self.assertIn('fórmulas', report['errors'][0]['message'])

    def test_excel_reads_actual_cells_when_dimension_metadata_is_stale(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(HEADERS)
        sheet.append(('Arena', 'Material', 'm3', 12.5))
        source = io.BytesIO()
        workbook.save(source)
        rewritten = io.BytesIO()
        with ZipFile(source) as original, ZipFile(rewritten, 'w') as updated:
            for name in original.namelist():
                payload = original.read(name)
                if name == 'xl/worksheets/sheet1.xml':
                    payload = re.sub(rb'<dimension ref="[^"]+"', b'<dimension ref="A1"', payload)
                updated.writestr(name, payload)
        self.assertEqual(read_resource_rows(rewritten.getvalue(), 'xlsx')['rows'][0]['name'], 'Arena')

    def test_bad_encoding_shape_and_file_limits(self):
        header = (';'.join(HEADERS) + '\n').encode()
        with self.assertRaisesRegex(ValueError, 'UTF-8'):
            read_resource_rows(header + b'\xff', 'csv')
        with self.assertRaisesRegex(ValueError, 'encabezados CSV'):
            read_resource_rows(b'"encabezado sin cierre', 'csv')
        with self.assertRaisesRegex(ValueError, 'filas'):
            read_resource_rows(header + b'Arena;Material;m3;10\n' * (MAX_ROWS + 1), 'csv')
        with self.assertRaisesRegex(ValueError, '1 MiB'):
            read_resource_rows(b'a' * (MAX_BYTES + 1), 'csv')

    def test_excel_rejects_oversized_archive_and_unsafe_xml(self):
        source = io.BytesIO()
        with ZipFile(source, 'w', compression=ZIP_DEFLATED) as archive:
            archive.writestr('xl/worksheets/sheet1.xml', b' ' * (4 * MAX_BYTES + 1))
        with self.assertRaisesRegex(ValueError, 'límites'):
            read_resource_rows(source.getvalue(), 'xlsx')

        source = io.BytesIO()
        with ZipFile(source, 'w') as archive:
            archive.writestr('xl/worksheets/sheet1.xml', '<!DOCTYPE sheet><sheet/>')
        with self.assertRaisesRegex(ValueError, 'XLSX válida'):
            read_resource_rows(source.getvalue(), 'xlsx')

    def test_both_download_templates_match_the_reader(self):
        for file_format in ('csv', 'xlsx'):
            with self.subTest(file_format=file_format):
                with self.assertRaisesRegex(ValueError, 'al menos un recurso'):
                    read_resource_rows(resource_template(file_format), file_format)


class ResourceImportCases:
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.password = secrets.token_urlsafe(24)
        store = Store(root / 'source.db')
        self.addCleanup(store.close)
        with patch('core.ITERATIONS', 1000):
            store.create_admin('import_editor', self.password)
        self.store = self.open_store(root, store)
        self.store.login('import_editor', self.password)
        self.source = resource_template('csv') + b'Arena;Material;m3;10,50\nPiedra;Material;m3;12\n'

    def test_malformed_csv_reports_first_physical_line_and_does_not_insert(self):
        source = resource_template('csv') + b'Arena;Material;m3;10\n\n"Piedra;Material;m3;12\n'
        report = self.store.preview_resource_import(source, 'csv')
        self.assertEqual([row['row'] for row in report['rows']], [2])
        self.assertEqual([error['row'] for error in report['errors']], [4])
        self.assertIn('estructura CSV', report['errors'][0]['message'])
        result = self.store.confirm_resource_import(source, 'csv', report['sha256'])
        self.assertEqual(result, {'created': [], 'errors': report['errors']})
        self.assertEqual(self.store.resources(), [])

    def test_confirm_is_bound_to_preview_and_rechecks_duplicates(self):
        store = self.store
        report = store.preview_resource_import(self.source, 'csv')
        self.assertEqual(len(report['rows']), 2)
        self.assertEqual(store.resources(), [])
        altered = self.source.replace(b'Piedra', b'Cemento')
        with self.assertRaisesRegex(ValueError, 'mismo archivo'):
            store.confirm_resource_import(altered, 'csv', report['sha256'])
        self.assertEqual(store.resources(), [])

        result = store.confirm_resource_import(self.source, 'csv', report['sha256'])
        self.assertEqual([row['code'] for row in result['created']], ['REC-000001', 'REC-000002'])
        self.assertEqual(result['errors'], [])
        retry = store.confirm_resource_import(self.source, 'csv', report['sha256'])
        self.assertEqual(retry['created'], [])
        self.assertEqual([error['row'] for error in retry['errors']], [2, 3])
        self.assertEqual(len(store.resources()), 2)

    def test_import_rejects_existing_and_in_file_duplicates_with_equivalent_units(self):
        store = self.store
        store.save_resource(None, 'Arena', 'Material', 'm3', '90')
        source = resource_template('csv') + (
            'Arena;Material;m³;90\nAgua;Material;m3;100\nAgua;Material;m³;100\n'
        ).encode('utf-8')
        report = store.preview_resource_import(source, 'csv')
        self.assertEqual([error['row'] for error in report['errors']], [2, 4])
        before = store.resources()
        outcome = store.confirm_resource_import(source, 'csv', report['sha256'])
        self.assertEqual(outcome['created'], [])
        self.assertEqual(store.resources(), before)
        self.assertEqual(before[0]['unit'], 'm3')

    def test_invalid_row_or_late_insert_failure_leaves_catalog_unchanged(self):
        store = self.store
        invalid = self.source.replace(b';12', b';-12')
        report = store.preview_resource_import(invalid, 'csv')
        result = store.confirm_resource_import(invalid, 'csv', report['sha256'])
        self.assertEqual(result['created'], [])
        self.assertEqual(result['errors'][0]['row'], 3)
        self.assertEqual(store.resources(), [])

        report = store.preview_resource_import(self.source, 'csv')
        insert = store._insert_resource

        def fail_second(code, *args):
            if code == 'REC-000002':
                raise sqlite3.IntegrityError('falla sintética de la segunda inserción')
            return insert(code, *args)

        with patch.object(store, '_insert_resource', side_effect=fail_second):
            with self.assertRaises(sqlite3.IntegrityError):
                store.confirm_resource_import(self.source, 'csv', report['sha256'])
        self.assertEqual(store.resources(), [])

    def test_excel_confirmation_persists_the_previewed_amount(self):
        workbook = Workbook()
        workbook.active.append(HEADERS)
        workbook.active.append(('Pintura', 'Material', 'l', 0.05))
        buffer = io.BytesIO()
        workbook.save(buffer)
        source = buffer.getvalue()
        report = self.store.preview_resource_import(source, 'xlsx')
        result = self.store.confirm_resource_import(source, 'xlsx', report['sha256'])
        self.assertEqual(result['errors'], [])
        resource, = self.store.resources()
        self.assertEqual(resource['id'], result['created'][0]['id'])
        self.assertEqual(resource['price'], '0.05')

    def test_catalog_permission_is_required_for_preview_and_confirmation(self):
        store = self.store
        report = store.preview_resource_import(self.source, 'csv')
        for account, role in (('test_terrain', 'Jefe de Terreno'), ('test_technical', 'Administrador')):
            with self.subTest(role=role):
                owner = store.actor
                with store.db:
                    store.db.execute(
                        'INSERT INTO users(name,salt,digest,iterations,role) '
                        'SELECT ?,salt,digest,iterations,? FROM users WHERE name=?',
                        (account, role, owner),
                    )
                store.login(account, self.password)
                try:
                    with self.assertRaises(PermissionError):
                        store.preview_resource_import(self.source, 'csv')
                    with self.assertRaises(PermissionError):
                        store.confirm_resource_import(self.source, 'csv', report['sha256'])
                finally:
                    store.actor = owner
        self.assertEqual(store.resources(), [])


class SQLiteResourceImportTests(ResourceImportCases, unittest.TestCase):
    def open_store(self, root, source):
        return source


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaResourceImportTests(ResourceImportCases, unittest.TestCase):
    def open_store(self, root, source):
        import pymysql
        from maria_store import MariaStore

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_import_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'import', token)

        migrate(source.path, config, root / 'migration.json')
        store = MariaStore(config, root / 'cache')
        self.addCleanup(store.close)
        return store
