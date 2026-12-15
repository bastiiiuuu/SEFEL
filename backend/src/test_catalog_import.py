import csv
import io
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

from openpyxl import load_workbook

from catalog_import import catalog_template
from core import Store
from maria_store import MariaStore
from migrate_to_maria import migrate


def template_with_data(catalog, file_format, rows):
    template = catalog_template(catalog, file_format)
    if file_format == 'csv':
        buffer = io.StringIO(newline='')
        csv.writer(buffer, delimiter=';').writerows(rows)
        return template + buffer.getvalue().encode('utf-8')
    with io.BytesIO() as buffer:
        workbook = load_workbook(io.BytesIO(template))
        for row in rows:
            workbook.active.append(row)
        workbook.save(buffer)
        workbook.close()
        return buffer.getvalue()


class CatalogImportCases:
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
            self.steel = source.save_resource('REC-ACERO', 'Acero', 'Material', 'kg', '11.2')
            source.save_resource('REC-AGUA', 'Agua', 'Material', 'l', '1.5')
            self.apu = source.save_apu('APU-BASE', 'Base manual', 'm2')
            source.set_apu_component(self.apu, self.steel, '2')
        self.prepare_storage()

    def connect(self):
        store = self.open_store()
        store.actor = 'manager'
        return closing(store)

    def import_bundle(self, store, catalog, file_format, rows):
        file = template_with_data(catalog, file_format, rows)
        preview = store.preview_catalog_import(catalog, file, file_format)
        self.assertEqual(preview['errors'], [])
        result = store.confirm_catalog_import(catalog, file, file_format, preview['sha256'])
        self.assertEqual(result['errors'], [])
        return preview, result

    def test_malformed_catalog_csv_blocks_the_whole_import(self):
        with self.connect() as store:
            before = (store.apus(), store.items())
            examples = (
                ('apu', ('nuevo', 'APU sintético', 'm2', 'REC-ACERO', '1')),
                ('partidas', ('nueva', 'Partida sintética', 'Descripción', 'm2', 'APU-BASE', '1')),
            )
            for catalog, row in examples:
                with self.subTest(catalog=catalog):
                    source = template_with_data(catalog, 'csv', [row]) + b'"registro sin cierre\n'
                    report = store.preview_catalog_import(catalog, source, 'csv')
                    self.assertEqual([group['row'] for group in report['groups']], [2])
                    self.assertEqual([error['row'] for error in report['errors']], [3])
                    result = store.confirm_catalog_import(catalog, source, 'csv', report['sha256'])
                    self.assertEqual(result, {'created': [], 'errors': report['errors']})
                    self.assertEqual((store.apus(), store.items()), before)

    def test_xlsx_apu_and_csv_partida_preserve_relationships_and_precision(self):
        with self.connect() as store:
            preview, apus = self.import_bundle(store, 'apu', 'xlsx', [
                ('capa', 'Capa', 'm2', 'rec-acero', '0,125001'),
                ('capa', 'Capa', 'm2', 'REC-AGUA', '2.5'),
            ])
            apu, = apus['created']
            self.assertEqual(apu['linked_rows'], [2, 3])
            self.assertEqual([row['quantity'] for row in preview['groups'][0]['links']], ['0.125001', '2.5'])
            self.assertEqual(store.apu_template_cost(apu['id']), Decimal('5.1500112'))

            _, result = self.import_bundle(store, 'partidas', 'csv', [
                ('pa', 'Partida compuesta', 'Trabajo sintético', 'm2', apu['code'], '1.25'),
                ('pa', 'Partida compuesta', 'Trabajo sintético', 'm2', 'APU-BASE', '0,5'),
            ])
            item, = result['created']
            self.assertEqual((item['reference'], item['linked_rows']), ('pa', [2, 3]))
            self.assertEqual({row['id']: Decimal(row['factor']) for row in store.item_apus(item['id'])},
                             {apu['id']: Decimal('1.25'), self.apu: Decimal('0.5')})
            self.assertEqual(store.apu_cost(item['id']), Decimal('17.637514'))

    def test_confirm_rejects_changed_costs_or_components_in_preview_dependencies(self):
        with self.connect() as store:
            steel = next(resource for resource in store.resources() if resource['id'] == self.steel)
            cases = (
                ('apu', 'xlsx', ('mezcla', 'Mezcla sintética', 'm2', 'REC-ACERO', '1'),
                 lambda: store.save_resource(steel['code'], steel['name'], steel['category'], steel['unit'],
                                             '12.5', rid=self.steel), store.apus),
                ('partidas', 'csv', ('obra', 'Partida sintética', 'Descripción', 'm2', 'APU-BASE', '1'),
                 lambda: store.set_apu_component(self.apu, self.steel, '3'), store.items),
            )
            for catalog, file_format, row, change, records in cases:
                with self.subTest(catalog=catalog):
                    source = template_with_data(catalog, file_format, [row])
                    original = store.preview_catalog_import(catalog, source, file_format)
                    self.assertEqual(original['errors'], [])
                    before = records()
                    change()
                    with self.assertRaisesRegex(ValueError, 'vista previa'):
                        store.confirm_catalog_import(catalog, source, file_format, original['sha256'])
                    self.assertEqual(records(), before)

                    updated = store.preview_catalog_import(catalog, source, file_format)
                    self.assertNotEqual(original['sha256'], updated['sha256'])
                    store.save_resource(None, 'Recurso ajeno al lote', 'Material', 'kg', '1')
                    self.assertEqual(store.preview_catalog_import(catalog, source, file_format)['sha256'], updated['sha256'])
                    confirmed = store.confirm_catalog_import(catalog, source, file_format, updated['sha256'])
                    self.assertEqual(confirmed['errors'], [])
                    self.assertEqual(len(confirmed['created']), 1)

    def test_partida_import_and_manual_links_accept_equivalent_unit_spellings(self):
        with self.connect() as store:
            preview, result = self.import_bundle(store, 'partidas', 'xlsx', [
                ('base', 'Partida de ensayo', 'Descripción', 'm²', 'APU-BASE', 0.5),
            ])
            self.assertEqual(preview['groups'][0]['links'][0]['unit'], 'm2')
            item, = result['created']
            self.assertEqual(store.apu_cost(item['id']), Decimal('11.2'))
            self.assertEqual(next(row['unit'] for row in store.items() if row['id'] == item['id']), 'm²')
            duplicate = template_with_data('partidas', 'csv', [
                ('otra', 'Partida de ensayo', 'Descripción', 'm2', 'APU-BASE', '0.5'),
            ])
            result = store.preview_catalog_import('partidas', duplicate, 'csv')
            self.assertIn('Ya existe', result['errors'][0]['message'])

            manual = store.save_item(None, 'Partida manual', 'Descripción', 'm²', create_apu=False)
            store.link_apu(manual, self.apu, '1.25')
            self.assertEqual(store.apu_cost(manual), Decimal('28'))
            volume = store.save_item(None, 'Partida de volumen', 'Descripción', 'm³', create_apu=False)
            with self.assertRaisesRegex(ValueError, 'unidad'):
                store.link_apu(volume, self.apu)
            self.assertEqual(store.item_apus(volume), [])

    def test_apu_import_reports_duplicate_when_only_unit_spelling_changes(self):
        with self.connect() as store:
            template = template_with_data('apu', 'csv', [
                ('base', 'Base manual', 'm²', 'REC-ACERO', '2'),
            ])
            preview = store.preview_catalog_import('apu', template, 'csv')
            self.assertEqual([entry['row'] for entry in preview['errors']], [2])
            self.assertIn('Ya existe', preview['errors'][0]['message'])
            before = store.apus()
            result = store.confirm_catalog_import('apu', template, 'csv', preview['sha256'])
            self.assertEqual(result['created'], [])
            self.assertEqual(store.apus(), before)

    def test_excel_numeric_cells_accept_six_decimal_places_without_rounding(self):
        with self.connect() as store:
            preview, result = self.import_bundle(store, 'apu', 'xlsx', [
                ('num', 'APU de precisión', 'm2', 'REC-ACERO', 0.000001),
            ])
            apu, = result['created']
            self.assertEqual(preview['groups'][0]['links'][0]['quantity'], '0.000001')
            self.assertEqual(store.apu_template_cost(apu['id']), Decimal('0.0000112'))

            preview, result = self.import_bundle(store, 'partidas', 'xlsx', [
                ('num', 'Partida de precisión', 'Descripción', 'm2', 'APU-BASE', 0.000001),
            ])
            item, = result['created']
            self.assertEqual(preview['groups'][0]['links'][0]['quantity'], '0.000001')
            self.assertEqual(store.apu_cost(item['id']), Decimal('0.0000224'))

            invalid = template_with_data('apu', 'xlsx', [
                ('escala', 'Consumo fuera de escala', 'm2', 'REC-ACERO', 0.0000001),
                ('texto', 'Consumo en texto exponencial', 'm2', 'REC-ACERO', '1e-6'),
            ])
            rejected = store.preview_catalog_import('apu', invalid, 'xlsx')
            self.assertEqual([error['row'] for error in rejected['errors']], [2, 3])
            self.assertEqual(store.confirm_catalog_import('apu', invalid, 'xlsx', rejected['sha256'])['created'], [])

    def test_csv_and_xlsx_import_alternate_formats_and_report_replayed_group(self):
        with self.connect() as store:
            apus = [('tarea', 'Mezcla', 'm2', 'REC-AGUA', '1')]
            _, apu_result = self.import_bundle(store, 'apu', 'csv', apus)
            apu, = apu_result['created']
            items = [('p1', 'Partida', 'Descripción', 'm2', apu['code'], '1')]
            _, items_result = self.import_bundle(store, 'partidas', 'xlsx', items)
            self.assertEqual(len(items_result['created']), 1)
            for catalog, file_format, rows in (('apu', 'csv', apus), ('partidas', 'xlsx', items)):
                file = template_with_data(catalog, file_format, rows)
                replay = store.preview_catalog_import(catalog, file, file_format)
                self.assertEqual(replay['errors'][0]['row'], 2)
                self.assertEqual(store.confirm_catalog_import(catalog, file, file_format, replay['sha256'])['created'], [])

    def test_rows_report_bad_links_duplicate_components_and_conflicting_group_data(self):
        with self.connect() as store:
            file = template_with_data('partidas', 'csv', [
                ('a', 'Partida', 'Descripción', 'm2', 'APU-BASE', '1'),
                ('a', 'Partida', 'Descripción', 'm2', 'APU-BASE', '2'),
                ('b', 'Unidad distinta', 'Descripción', 'kg', 'APU-BASE', '1'),
                ('a', 'Nombre distinto', 'Descripción', 'm2', 'APU-BASE', '1'),
                ('c', 'Partida sin APU', 'Descripción', 'm2', 'APU-AUSENTE', '1'),
                ('d', 'Partida', 'Descripción', 'm2', 'APU-BASE', '1'),
            ])
            preview = store.preview_catalog_import('partidas', file, 'csv')
            self.assertEqual([row['row'] for row in preview['errors']], [3, 4, 5, 6, 7])
            self.assertEqual(store.confirm_catalog_import('partidas', file, 'csv', preview['sha256'])['created'], [])
            self.assertEqual(store.items(), [])

    def test_confirm_rejects_retargeted_code_and_late_failure_rolls_back_group_and_links(self):
        with self.connect() as store:
            apu_file = template_with_data('apu', 'csv', [('capa', 'Capa', 'm2', 'REC-ACERO', '1')])
            preview = store.preview_catalog_import('apu', apu_file, 'csv')
            store.save_resource('REC-HIST', 'Acero', 'Material', 'kg', '11.2', rid=self.steel)
            replacement = store.save_resource('REC-ACERO', 'Acero', 'Material', 'kg', '11.2')
            self.assertNotEqual(self.steel, replacement)
            with self.assertRaisesRegex(ValueError, 'registros relacionados'):
                store.confirm_catalog_import('apu', apu_file, 'csv', preview['sha256'])
            self.assertEqual(len(store.apus()), 1)

            items_file = template_with_data('partidas', 'csv', [
                ('pa', 'Primera', 'Descripción', 'm2', 'APU-BASE', '1'),
                ('pb', 'Segunda', 'Descripción', 'm2', 'APU-BASE', '2'),
            ])
            items_preview = store.preview_catalog_import('partidas', items_file, 'csv')
            write = store._write_item_apu

            def fail_second(iid, aid, factor):
                if factor == '2':
                    raise sqlite3.IntegrityError('Fallo sintético después de crear el segundo registro')
                write(iid, aid, factor)

            with patch.object(store, '_write_item_apu', side_effect=fail_second), self.assertRaises(sqlite3.IntegrityError):
                store.confirm_catalog_import('partidas', items_file, 'csv', items_preview['sha256'])
            self.assertEqual(store.items(), [])
            self.assertEqual(store.apu_items(self.apu), [])
            store.actor = 'terrain'
            with self.assertRaises(PermissionError):
                store.preview_catalog_import('partidas', items_file, 'csv')
            with self.assertRaises(PermissionError):
                store.confirm_catalog_import('partidas', items_file, 'csv', items_preview['sha256'])

    def test_parallel_confirmation_creates_one_catalog_group(self):
        file = template_with_data('apu', 'csv', [('capa', 'Capa', 'm2', 'REC-AGUA', '1')])
        with self.connect() as store:
            preview = store.preview_catalog_import('apu', file, 'csv')
        barrier = Barrier(2)

        def confirm():
            barrier.wait(timeout=10)
            with self.connect() as store:
                return store.confirm_catalog_import('apu', file, 'csv', preview['sha256'])

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = (pool.submit(confirm), pool.submit(confirm))
            reports = [first.result(), second.result()]
        self.assertEqual(sorted(len(report['created']) for report in reports), [0, 1])
        self.assertEqual(sorted(len(report['errors']) for report in reports), [0, 1])


class SQLiteCatalogImportTests(CatalogImportCases, unittest.TestCase):
    def prepare_storage(self):
        pass

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaCatalogImportTests(CatalogImportCases, unittest.TestCase):
    def prepare_storage(self):
        import pymysql

        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        self.config['database'] = 'sefel_test_catalog_' + token
        connection = pymysql.connect(host=self.config['host'], port=self.config['port'], user=self.config['user'],
                                     password=self.config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{self.config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, self.config.copy(), 'catalog', token)
        migrate(self.path, self.config, self.root / 'migration.json')

    def authenticated_catalog_api(self, *, over_tcp=False):
        from fastapi.testclient import TestClient
        from api_server import create_app
        from test_http_loopback import loopback_client
        from workers import password_material

        password = secrets.token_urlsafe(24)
        with self.connect() as store:
            salt, digest, iterations = password_material(password)
            with store.db:
                store.db.execute("UPDATE users SET salt=?,digest=?,iterations=? WHERE name='manager'",
                                 (salt, digest, iterations))
        app = create_app(self.path, self.root / 'sessions.sqlite3', store_factory=self.open_store,
                         trusted_hosts=('127.0.0.1' if over_tcp else 'testserver',))
        client = self.enterContext(loopback_client(app) if over_tcp else TestClient(app))
        login = client.post('/v1/login', json={'name': 'manager', 'password': password})
        self.assertEqual(login.status_code, 200, login.text)
        return client, {'Authorization': 'Bearer ' + login.json()['token']}

    def test_catalog_import_body_limit_over_tcp(self):
        from resource_import import MAX_BYTES
        from test_http_loopback import streamed

        client, auth = self.authenticated_catalog_api(over_tcp=True)
        resources = '/v1/catalog/import/recursos/csv'
        template = client.get(f'{resources}/template', headers=auth)
        self.assertEqual(template.status_code, 200)
        names = [f'Recurso sintético TCP {index:02d}'.encode() for index in range(16)]
        suffix = b';Material;kg;4.25\n'
        base_size = len(template.content) + sum(len(name) + len(suffix) for name in names)
        padding, remainder = divmod(MAX_BYTES - base_size, len(names))
        content = template.content + b''.join(
            name + b' ' * (padding + (index < remainder)) + suffix
            for index, name in enumerate(names)
        )
        self.assertEqual(len(content), MAX_BYTES)

        def preview(path, data):
            response = client.post(f'{path}/preview', headers=auth, content=streamed(data))
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.request.headers.get('transfer-encoding'), 'chunked')
            self.assertEqual(response.json()['errors'], [])
            return {**auth, 'If-Match': response.headers['X-SEFEL-Revision'],
                    'X-SEFEL-Import-SHA256': response.json()['sha256']}

        def confirm(path, data, headers, expected=200):
            response = client.post(f'{path}/confirm', headers=headers, content=streamed(data))
            self.assertEqual(response.status_code, expected, response.text)
            return response

        headers = preview(resources, content)
        self.assertEqual(headers['If-Match'], template.headers['X-SEFEL-Revision'])
        too_large = client.post(f'{resources}/preview', headers=auth, content=streamed(content + b'\n'))
        self.assertEqual(too_large.status_code, 413, too_large.text)
        confirm(resources, content + b'\n', headers, 413)
        changed = content.replace(names[0], names[0][:-1] + b'X', 1)
        self.assertEqual(len(changed), len(content))
        confirm(resources, changed, headers, 422)
        self.assertEqual(client.get(f'{resources}/template', headers=auth).headers['X-SEFEL-Revision'],
                         headers['If-Match'])

        created = confirm(resources, content, headers).json()['created']
        self.assertEqual(len(created), len(names))
        confirm(resources, content, headers, 409)

    def test_http_import_links_resources_apu_and_partidas_at_exact_cost(self):
        client, headers = self.authenticated_catalog_api()

        def import_file(catalog, file_format, content, expected_errors=()):
            route = f'/v1/catalog/import/{catalog}/{file_format}'
            preview = client.post(route + '/preview', headers=headers, content=content)
            self.assertEqual(preview.status_code, 200, preview.text)
            self.assertEqual([entry['row'] for entry in preview.json()['errors']], list(expected_errors))
            confirmation = client.post(route + '/confirm', content=content, headers={
                **headers, 'If-Match': preview.headers['X-SEFEL-Revision'],
                'X-SEFEL-Import-SHA256': preview.json()['sha256'],
            })
            self.assertEqual(confirmation.status_code, 200, confirmation.text)
            return confirmation.json()

        template = client.get('/v1/catalog/import/recursos/csv/template', headers=headers)
        self.assertEqual(template.status_code, 200)
        resource, = import_file('recursos', 'csv', template.content + b'Muestra;Material;kg;4.25\n')['created']

        rows = [('capa', 'Capa', 'm²', resource['code'], '0.125001')]
        invalid = template_with_data('apu', 'xlsx', rows + [('capa', 'Capa', 'm²', 'NO-EXISTE', '1')])
        with self.connect() as store:
            before = store.apus()
        result = import_file('apu', 'xlsx', invalid, expected_errors=(3,))
        self.assertEqual(result['created'], [])
        with self.connect() as store:
            self.assertEqual(store.apus(), before)

        apu, = import_file('apu', 'xlsx', template_with_data('apu', 'xlsx', rows))['created']
        partida = template_with_data('partidas', 'csv',
                                    [('pa', 'Partida importada', 'Ensayo', 'm2', apu['code'], '2')])
        item, = import_file('partidas', 'csv', partida)['created']
        with self.connect() as store:
            self.assertEqual(store.apu_cost(item['id']), Decimal('1.0625085'))
            self.assertEqual(store.item_apus(item['id'])[0]['id'], apu['id'])

    def test_http_preview_revalidates_related_cost_before_confirmation(self):
        client, headers = self.authenticated_catalog_api()
        content = template_with_data('apu', 'csv', [('A1', 'Estructura', 'm2', 'REC-ACERO', '2')])
        path = '/v1/catalog/import/apu/csv'
        preview = client.post(path + '/preview', headers=headers, content=content)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()['errors'], [])
        with self.connect() as store, store.db:
            store.db.execute('UPDATE resources SET price=? WHERE id=?', ('13.2', self.steel))
        confirm = client.post(path + '/confirm', headers={**headers, 'If-Match':preview.headers['X-SEFEL-Revision'],
                              'X-SEFEL-Import-SHA256':preview.json()['sha256']}, content=content)
        self.assertEqual(confirm.status_code, 422, confirm.text)
        fresh = client.post(path + '/preview', headers=headers, content=content)
        confirm = client.post(path + '/confirm', headers={**headers, 'If-Match':fresh.headers['X-SEFEL-Revision'],
                              'X-SEFEL-Import-SHA256':fresh.json()['sha256']}, content=content)
        self.assertEqual(confirm.status_code, 200, confirm.text)
        self.assertEqual(len(confirm.json()['created']), 1)

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')
