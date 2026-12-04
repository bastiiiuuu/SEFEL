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


class SQLiteReceiptTests(ReceiptCases, unittest.TestCase):
    def open_store(self, source):
        with source.db:
            source.db.execute('DROP TABLE expense_receipt_chunks')
            source.db.execute('DROP TABLE expense_receipts')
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
        config['database'] = 'sefel_test_receipt_' + secrets.token_hex(8)
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        migrate(source.path, config, self.root / 'migration.json')
        store = MariaStore(config, self.root / 'cache')
        self.addCleanup(store.close)
        return store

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

    def test_large_valid_image_round_trips_through_mariadb(self):
        pixels = random.Random(42).randbytes(1800 * 1800 * 3)
        file = io.BytesIO()
        Image.frombytes('RGB', (1800, 1800), pixels).save(file, format='PNG', compress_level=0)
        content = file.getvalue()
        self.assertTrue(9_500_000 < len(content) <= MAX_RECEIPT_BYTES)
        pid, expense = self.projects[0]
        receipt = self.store.add_expense_receipt(pid, expense, 'escaneo.png', content)
        self.assertEqual(self.store.expense_receipt(pid, expense, receipt)['content'], content)
        chunks = self.store.db.execute('SELECT COUNT(*) AS total FROM expense_receipt_chunks WHERE receipt_id=?',
                                       (receipt,)).fetchone()
        self.assertGreater(chunks['total'], 1)
