import hashlib
import io
import json
import os
import random
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pypdf import PdfWriter

from core import PROJECT_STATES, Store
from maria_store import MariaStore
from migrate_to_maria import migrate
from receipts import MAX_RECEIPT_BYTES, validate_receipt


def sample_image(format='PNG'):
    output = io.BytesIO()
    Image.new('RGB', (24, 16), (10, 120, 220)).save(output, format=format)
    return output.getvalue()


def sample_large_image():
    pixels = random.Random(42).randbytes(1800 * 1800 * 3)
    file = io.BytesIO()
    Image.frombytes('RGB', (1800, 1800), pixels).save(file, format='PNG', compress_level=0)
    return file.getvalue()


def sample_pdf(*, encrypted=False, embedded=False):
    writer = PdfWriter()
    writer.add_blank_page(120, 160)
    if encrypted:
        writer.encrypt('sample-password')
    if embedded:
        writer.add_attachment('entrada.txt', b'Texto de ensayo')
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class ReceiptValidationTests(unittest.TestCase):
    def test_png_with_corrupt_chunk_checksum_is_a_validation_error(self):
        import base64
        content = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII='
        )
        with self.assertRaisesRegex(ValueError, 'imagen'):
            validate_receipt('plano.png', content)

    def test_format_comes_from_decoded_content(self):
        for name, content, media_type in (
            ('escaneo.pdf', sample_pdf(), 'application/pdf'),
            ('Boleta.PNG', sample_image(), 'image/png'),
            ('factura.jpeg', sample_image('JPEG'), 'image/jpeg'),
        ):
            with self.subTest(name=name):
                self.assertEqual(validate_receipt(name, content), (name, media_type))

    def test_unsafe_names_corrupt_files_and_limits_are_rejected(self):
        for name in ('../boleta.png', 'ruta\\boleta.png', 'boleta\r\n.png'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'nombre'):
                validate_receipt(name, sample_image())
        with self.assertRaisesRegex(ValueError, 'extensión'):
            validate_receipt('foto.pdf', sample_image())
        with self.assertRaises(ValueError):
            validate_receipt('foto.png', sample_image()[:20])
        with self.assertRaisesRegex(ValueError, '10 MB'):
            validate_receipt('grande.pdf', b' ' * (MAX_RECEIPT_BYTES + 1))
        for content in (b'%PDF-1.7\n%%EOF', sample_pdf(encrypted=True), sample_pdf(embedded=True)):
            with self.assertRaisesRegex(ValueError, 'PDF'):
                validate_receipt('boleta.pdf', content)


class ReceiptCases:
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        source = Store(self.root / 'source.sqlite3')
        self.addCleanup(source.close)
        with source.db:
            for account, role in (('manager', 'Cargo Mayor'), ('site', 'Jefe de Terreno'),
                                  ('technical', 'Administrador')):
                source.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                  (account, b'0', b'0', 1000, role))
        with source.db:source.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
        source.actor = 'manager'
        source.seed_demo()
        self.projects = []
        for code in ('REC-A', 'REC-B'):
            bid = source.save_budget(code, '2026-11-24', code, 'Cliente sintético')
            source.add_line(bid, source.items()[0]['id'], '1')
            source.issue(bid)
            source.document_bytes(bid, b'%PDF-test-canonical')
            source.mark_sent(bid)
            pid = source.projects()[0]['id']
            source.advance_project(pid, PROJECT_STATES[1])
            expense = source.add_expense(pid, 'Material', '2026-11-24', 'Compra', '5.23')
            self.projects.append((pid, expense))
        self.store = self.open_store(source)
        self.store.actor = 'manager'

    def test_receipt_checks_project_expense_and_assignment_on_each_operation(self):
        store = self.store
        pid, expense = self.projects[0]
        other, other_expense = self.projects[1]
        payload = sample_image()
        other_receipt = store.add_expense_receipt(other, other_expense, 'otra.png', payload)
        with store.db:
            store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'site'))
        store.actor = 'site'
        receipt = store.add_expense_receipt(pid, expense, 'boleta.png', payload)
        self.assertEqual(store.add_expense_receipt(pid, expense, 'reenvío.png', payload), receipt)
        metadata, = store.expense_receipts(pid, expense)
        self.assertNotIn('content', metadata)
        self.assertEqual(metadata['uploader'], 'site')
        self.assertEqual(metadata['sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual(store.expense_receipt(pid, expense, receipt)['content'], payload)
        with self.assertRaises(PermissionError):
            store.expense_receipts(other, other_expense)
        with self.assertRaises(PermissionError):
            store.add_expense_receipt(other, other_expense, 'ajena.png', payload)
        with self.assertRaises(ValueError):
            store.expense_receipts(pid, other_expense)
        with self.assertRaises(ValueError):
            store.expense_receipt(pid, expense, other_receipt)
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'site'))
        with self.assertRaises(PermissionError):
            store.expense_receipt(pid, expense, receipt)
        store.actor = 'technical'
        with self.assertRaises(PermissionError):
            store.expense_receipts(pid, expense)

    def test_hash_tampering_and_audit_failure_do_not_change_costs(self):
        store = self.store
        pid, expense = self.projects[0]
        original = store.cost_summary(pid)
        payload = sample_pdf()
        with patch.object(store, 'event', side_effect=RuntimeError('Falla sintética')):
            with self.assertRaises(RuntimeError):
                store.add_expense_receipt(pid, expense, 'boleta.pdf', payload)
        self.assertEqual(store.expense_receipts(pid, expense), [])
        receipt = store.add_expense_receipt(pid, expense, 'boleta.pdf', payload)
        self.assertEqual(store.cost_summary(pid), original)
        with store.db:
            altered = payload[:-1] + b' '
            self.assertNotEqual(altered, payload)
            store.db.execute('UPDATE expense_receipt_chunks SET content=? WHERE receipt_id=? AND part_number=0',
                             (altered, receipt))
        with self.assertRaisesRegex(ValueError, 'integridad'):
            store.expense_receipt(pid, expense, receipt)

    def test_retry_requires_integrity_of_the_existing_receipt_or_document(self):
        store = self.store
        pid, expense = self.projects[0]
        costs = store.cost_summary(pid)
        payload = sample_image()
        cases = (
            ('comprobante', store.add_expense_receipt, (pid, expense), store.expense_receipts,
             'UPDATE expense_receipt_chunks SET content=? WHERE receipt_id=? AND part_number=0'),
            ('documento', store.add_project_document, (pid,), store.project_documents,
             'UPDATE project_document_chunks SET content=? WHERE document_id=? AND part_number=0'),
        )
        for label, add, identifiers, listing, damage in cases:
            with self.subTest(attachment=label):
                identifier = add(*identifiers, 'original.png', payload)
                self.assertEqual(add(*identifiers, 'reenvio.png', payload), identifier)
                metadata = listing(*identifiers)
                with store.db:
                    store.db.execute(damage, (payload[:-1], identifier))
                with self.assertRaisesRegex(ValueError, 'integridad'):
                    add(*identifiers, 'reenvio.png', payload)
                self.assertEqual(listing(*identifiers), metadata)
        self.assertEqual(store.cost_summary(pid), costs)

    def test_download_and_retry_reject_inconsistent_attachment_metadata_or_segments(self):
        store = self.store
        pid, expense = self.projects[0]
        payload = sample_image()
        cases = (
            ('comprobante', store.add_expense_receipt, store.expense_receipt, (pid, expense),
             'expense_receipts', 'expense_receipt_chunks', 'receipt_id'),
            ('documento', store.add_project_document, store.project_document, (pid,),
             'project_documents', 'project_document_chunks', 'document_id'),
        )
        for name, add, download, args, table, chunks, key in cases:
            with self.subTest(attachment=name):
                identifier = add(*args, 'original.png', payload)
                changes = (
                    (f'UPDATE {table} SET file_name=? WHERE id=?', ('original.jpg', identifier),
                     ('original.png', identifier)),
                    (f'UPDATE {table} SET file_name=?,media_type=? WHERE id=?',
                     ('original.pdf', 'application/pdf', identifier), ('original.png', 'image/png', identifier)),
                    (f'UPDATE {chunks} SET part_number=? WHERE {key}=?', (1, identifier), (0, identifier)),
                )
                for statement, invalid, original in changes:
                    with self.subTest(change=invalid[0]):
                        with store.db:
                            store.db.execute(statement, invalid)
                        try:
                            with self.assertRaisesRegex(ValueError, 'integridad'):
                                download(*args, identifier)
                            with self.assertRaisesRegex(ValueError, 'integridad'):
                                add(*args, 'reintento.png', payload)
                        finally:
                            with store.db:
                                store.db.execute(statement, original)
                self.assertEqual(download(*args, identifier)['content'], payload)

    def test_finalized_projects_and_voided_expenses_keep_receipts_readable(self):
        store = self.store
        pid, expense = self.projects[0]
        receipt = store.add_expense_receipt(pid, expense, 'boleta.pdf', sample_pdf())
        store.void_expense(pid, expense, 'Anulación de ensayo')
        with self.assertRaisesRegex(ValueError, 'anulado'):
            store.add_expense_receipt(pid, expense, 'otra.png', sample_image())
        for state in PROJECT_STATES[2:]:
            store.advance_project(pid, state)
        self.assertEqual(store.expense_receipt(pid, expense, receipt)['media_type'], 'application/pdf')
        with self.assertRaisesRegex(ValueError, 'finalizado'):
            store.add_expense_receipt(pid, expense, 'otra.png', sample_image())

    def test_project_documents_check_scope_on_upload_list_and_download(self):
        store = self.store
        pid, expense = self.projects[0]
        other, _ = self.projects[1]
        payload = sample_image()
        before = store.cost_summary(pid)
        foreign = store.add_project_document(other, 'otra-obra.png', payload)
        receipt = store.add_expense_receipt(pid, expense, 'boleta.png', payload)
        with store.db:
            store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'site'))
        store.actor = 'site'
        document = store.add_project_document(pid, 'respaldo.png', payload)
        self.assertEqual(store.add_project_document(pid, 'reenvío.png', payload), document)
        metadata, = store.project_documents(pid)
        self.assertEqual((metadata['project_id'], metadata['file_name'], metadata['uploader']),
                         (pid, 'respaldo.png', 'site'))
        self.assertNotIn('content', metadata)
        self.assertEqual(store.project_document(pid, document)['content'], payload)
        self.assertEqual(store.expense_receipt(pid, expense, receipt)['file_name'], 'boleta.png')
        with self.assertRaises(ValueError):
            store.project_document(pid, foreign)
        for action in (lambda: store.project_documents(other),
                       lambda: store.project_document(other, foreign),
                       lambda: store.add_project_document(other, 'fuera-de-alcance.png', payload)):
            with self.assertRaises(PermissionError):
                action()
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'site'))
        with self.assertRaises(PermissionError):
            store.project_document(pid, document)
        store.actor = 'technical'
        with self.assertRaises(PermissionError):
            store.project_documents(pid)
        store.actor = 'manager'
        self.assertEqual(store.cost_summary(pid), before)

    def test_project_document_failure_is_atomic_and_finalized_files_are_readable(self):
        store = self.store
        pid, _ = self.projects[0]
        payload = sample_pdf()
        with self.assertRaisesRegex(ValueError, 'extensión'):
            store.add_project_document(pid, 'documento.png', payload)
        with patch.object(store, 'event', side_effect=RuntimeError('Fallo sintético después de escribir')):
            with self.assertRaises(RuntimeError):
                store.add_project_document(pid, 'respaldo.pdf', payload)
        self.assertEqual(store.project_documents(pid), [])
        chunks = store.db.execute('SELECT COUNT(*) AS total FROM project_document_chunks').fetchone()
        self.assertEqual(chunks['total'], 0)
        document = store.add_project_document(pid, 'respaldo.pdf', payload)
        for state in PROJECT_STATES[2:]:
            store.advance_project(pid, state)
        self.assertEqual(store.project_document(pid, document)['content'], payload)
        with self.assertRaisesRegex(ValueError, 'finalizado'):
            store.add_project_document(pid, 'posterior.png', sample_image())
        with store.db:
            store.db.execute('DELETE FROM project_document_chunks WHERE document_id=?', (document,))
        with self.assertRaisesRegex(ValueError, 'integridad'):
            store.project_document(pid, document)


class SQLiteReceiptTests(ReceiptCases, unittest.TestCase):
    def open_store(self, source):
        with source.db:
            source.db.execute('DROP TABLE expense_receipt_chunks')
            source.db.execute('DROP TABLE expense_receipts')
            source.db.execute('DROP TABLE project_document_chunks')
            source.db.execute('DROP TABLE project_documents')
        upgraded = Store(source.path)
        self.addCleanup(upgraded.close)
        return upgraded


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaReceiptTests(ReceiptCases, unittest.TestCase):
    def open_store(self, source):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_receipt_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'receipt', token)
        migrate(source.path, config, self.root / 'migration.json')
        self.maria_config = config
        store = MariaStore(config, self.root / 'cache')
        self.addCleanup(self.close_fixture_store)
        return store

    def close_fixture_store(self):
        if self.store is not None:
            store, self.store = self.store, None
            store.close()

    def test_http_attachment_checks_scope_and_bytes_with_mariadb(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        from workers import password_material
        from unittest.mock import patch
        from contextlib import closing
        with patch('core.ITERATIONS', 1000):
            salt, digest, iterations = password_material('synthetic-password-2026')
        with self.store.db:
            self.store.db.execute("UPDATE users SET salt=?,digest=?,iterations=? WHERE name IN ('manager','site','technical')", (salt,digest,iterations))
        pid, expense = self.projects[0]
        with self.store.db:
            self.store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid,'site'))
        config = self.maria_config
        self.store.close()
        app = create_app(self.root / 'unused.sqlite3', self.root / 'http-sessions.sqlite3',
                         store_factory=lambda: MariaStore(config, self.root / 'http-cache'), trusted_hosts=('testserver',))
        with TestClient(app) as client:
            def auth(name):
                login = client.post('/v1/login', json={'name':name,'password':'synthetic-password-2026'})
                self.assertEqual(login.status_code, 200, login.text)
                return {'Authorization':'Bearer ' + login.json()['token']}
            manager, site, technical = auth('manager'), auth('site'), auth('technical')
            revision = client.post('/v1/call', headers=site, json={'method':'role'}).headers['X-SEFEL-Revision']
            root = f'/v1/projects/{pid}/expenses/{expense}/receipts'
            content = sample_image()
            uploaded = client.post(root, headers={**site,'If-Match':revision,'X-SEFEL-Filename':'boleta.png'}, content=content)
            self.assertEqual(uploaded.status_code, 200, uploaded.text)
            identifier = uploaded.json()['id']
            self.assertEqual(client.get(f'{root}/{identifier}', headers=manager).content, content)
            self.assertEqual(client.get(root, headers=technical).status_code, 403)

            document_root = f'/v1/projects/{pid}/documents'
            encoded_name = 'recepci%C3%B3n%20de%20obra.png'
            document_headers = {**site, 'If-Match': uploaded.headers['X-SEFEL-Revision'],
                                'X-SEFEL-Filename': encoded_name}
            scan = sample_large_image()
            self.assertTrue(9_500_000 < len(scan) <= MAX_RECEIPT_BYTES)
            document = client.post(document_root, headers=document_headers, content=scan)
            self.assertEqual(document.status_code, 200, document.text)
            listed = client.get(document_root, headers=manager)
            row, = listed.json()
            self.assertEqual(row['file_name'], 'recepción de obra.png')

            download = client.get(f'{document_root}/{document.json()["id"]}', headers=manager)
            self.assertEqual(download.status_code, 200)
            self.assertEqual(download.content, scan)
            self.assertEqual(download.headers['X-SEFEL-SHA256'], hashlib.sha256(scan).hexdigest())
            self.assertEqual(download.headers['Content-Type'], 'image/png')
            self.assertEqual(download.headers['Content-Disposition'], "attachment; filename*=UTF-8''" + encoded_name)
            self.assertEqual(download.headers['Cache-Control'], 'no-store')

            document_headers['If-Match'] = document.headers['X-SEFEL-Revision']
            oversized = client.post(document_root, headers=document_headers, content=b'0' * (MAX_RECEIPT_BYTES + 1))
            self.assertEqual(oversized.status_code, 413)
            unchanged = client.get(document_root, headers=manager)
            self.assertEqual(unchanged.json(), listed.json())
            self.assertEqual(unchanged.headers['X-SEFEL-Revision'], listed.headers['X-SEFEL-Revision'])

            with closing(MariaStore(config, self.root / 'http-cache')) as store, store.db:
                store.actor='manager'
                store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid,'site'))
            self.assertEqual(client.get(root, headers=site).status_code, 403)
            self.assertEqual(client.get(f'{document_root}/{document.json()["id"]}', headers=site).status_code, 403)
        self.store = MariaStore(config, self.root / 'cache')

    def test_additive_migration_can_be_reapplied_and_backup_preserves_receipt_bytes(self):
        store = self.store
        pid, expense = self.projects[0]
        with store.db:
            store.db.execute('DROP TABLE expense_receipt_chunks')
            store.db.execute('DROP TABLE expense_receipts')
        migration = Path(__file__).resolve().parents[2] / 'database' / '005_expense_receipts.sql'
        statements = [statement for statement in migration.read_text(encoding='utf-8').split(';')
                      if statement.strip()]
        for statement in statements:
            store.db.execute(statement)
        payload = sample_image('JPEG')
        receipt = store.add_expense_receipt(pid, expense, 'factura.jpg', payload)
        for statement in statements:
            store.db.execute(statement)
        self.assertEqual(store.expense_receipt(pid, expense, receipt)['content'], payload)
        backup = self.root / 'backup.sqlite3'
        store.backup(backup)
        restored = Store(backup)
        self.addCleanup(restored.close)
        restored.actor = 'manager'
        self.assertEqual(restored.expense_receipt(pid, expense, receipt)['content'], payload)
        self.assertEqual(restored.cost_summary(pid), store.cost_summary(pid))
        self.assertEqual(restored.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_exact_wire_limit_and_next_byte_over_tcp(self):
        from struct import pack
        from urllib.parse import quote
        from zlib import crc32

        from api_server import create_app
        from test_http_loopback import loopback_client, streamed
        from workers import password_material

        pid, expense = self.projects[0]
        password = secrets.token_urlsafe(24)
        salt, digest, iterations = password_material(password)
        with self.store.db:
            self.store.db.execute("UPDATE users SET salt=?,digest=?,iterations=? WHERE name='site'",
                                  (salt, digest, iterations))
            self.store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'site'))
        config = self.maria_config
        self.close_fixture_store()
        app = create_app(self.root / 'unused.sqlite3', self.root / 'tcp-sessions.sqlite3',
                         store_factory=lambda: MariaStore(config, self.root / 'tcp-cache'),
                         trusted_hosts=('127.0.0.1',))
        sample = sample_large_image()
        self.assertEqual(sample[-8:-4], b'IEND')
        chunk_size = MAX_RECEIPT_BYTES - len(sample) - 12
        label = b'Synthetic\x00'
        self.assertGreaterEqual(chunk_size, len(label))
        chunk = b'tEXt' + label + b'a' * (chunk_size - len(label))
        image = sample[:-12] + pack('>I', chunk_size) + chunk + pack('>I', crc32(chunk)) + sample[-12:]
        self.assertEqual(len(image), MAX_RECEIPT_BYTES)
        expected_hash = hashlib.sha256(image).hexdigest()
        endpoints = (f'/v1/projects/{pid}/documents', f'/v1/projects/{pid}/expenses/{expense}/receipts')
        with loopback_client(app) as client:
            login = client.post('/v1/login', json={'name': 'site', 'password': password})
            self.assertEqual(login.status_code, 200, login.text)
            auth = {'Authorization': 'Bearer ' + login.json()['token']}
            for endpoint in endpoints:
                with self.subTest(endpoint=endpoint):
                    baseline = client.get(endpoint, headers=auth)
                    self.assertEqual(baseline.status_code, 200)
                    headers = {**auth, 'If-Match': baseline.headers['X-SEFEL-Revision'],
                               'X-SEFEL-Filename': quote('recepción de ensayo.png')}
                    uploaded = client.post(endpoint, headers=headers, content=streamed(image))
                    self.assertEqual(uploaded.status_code, 200, uploaded.text)
                    self.assertEqual(uploaded.request.headers.get('transfer-encoding'), 'chunked')
                    latest = client.get(endpoint, headers=auth)
                    self.assertEqual(len(latest.json()), len(baseline.json()) + 1)
                    downloaded = client.get(f'{endpoint}/{uploaded.json()["id"]}', headers=auth)
                    self.assertEqual(downloaded.status_code, 200)
                    self.assertEqual(downloaded.content, image)
                    self.assertEqual(downloaded.headers['X-SEFEL-SHA256'], expected_hash)
                    headers['If-Match'] = latest.headers['X-SEFEL-Revision']
                    too_large = client.post(endpoint, headers=headers, content=streamed(image + b'0'))
                    self.assertEqual(too_large.status_code, 413, too_large.text)
                    after = client.get(endpoint, headers=auth)
                    self.assertEqual(after.json(), latest.json())
                    self.assertEqual(after.headers['X-SEFEL-Revision'], latest.headers['X-SEFEL-Revision'])

    def test_large_valid_image_round_trips_through_mariadb(self):
        content = sample_large_image()
        self.assertTrue(9_500_000 < len(content) <= MAX_RECEIPT_BYTES)
        pid, expense = self.projects[0]
        receipt = self.store.add_expense_receipt(pid, expense, 'escaneo.png', content)
        self.assertEqual(self.store.expense_receipt(pid, expense, receipt)['content'], content)
        chunks = self.store.db.execute('SELECT COUNT(*) AS total FROM expense_receipt_chunks WHERE receipt_id=?',
                                       (receipt,)).fetchone()
        self.assertGreater(chunks['total'], 1)
        document = self.store.add_project_document(pid, 'documento-obra.png', content)
        self.assertEqual(self.store.project_document(pid, document)['content'], content)
        chunks = self.store.db.execute('SELECT COUNT(*) AS total FROM project_document_chunks WHERE document_id=?',
                                       (document,)).fetchone()
        self.assertGreater(chunks['total'], 1)

    def test_project_document_migration_preserves_existing_receipts_and_backup(self):
        store = self.store
        pid, expense = self.projects[0]
        payload = sample_image('JPEG')
        receipt = store.add_expense_receipt(pid, expense, 'boleta.jpg', payload)
        with store.db:
            store.db.execute('DROP TABLE project_document_chunks')
            store.db.execute('DROP TABLE project_documents')
        migration = Path(__file__).resolve().parents[2] / 'database' / '010_project_documents.sql'
        statements = [statement for statement in migration.read_text(encoding='utf-8').split(';')
                      if statement.strip()]
        for statement in statements:
            store.db.execute(statement)
        document = store.add_project_document(pid, 'documento-obra.jpg', payload)
        for statement in statements:
            store.db.execute(statement)
        backup = self.root / 'project-documents.sqlite3'
        store.backup(backup)
        restored = Store(backup)
        self.addCleanup(restored.close)
        restored.actor = 'manager'
        self.assertEqual(restored.project_document(pid, document)['content'], payload)
        self.assertEqual(restored.expense_receipt(pid, expense, receipt)['content'], payload)
        self.assertEqual(restored.cost_summary(pid), store.cost_summary(pid))
