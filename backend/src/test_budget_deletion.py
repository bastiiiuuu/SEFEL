import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import Store


class BudgetDeletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite')
        with patch('core.ITERATIONS', 1000):
            self.store.create_admin('editor', 'testing-password-2026')
        self.store.login('editor', 'testing-password-2026')
        self.store.seed_demo()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def budget(self, code):
        return self.store.save_budget(code, '2026-12-18', 'Proyecto', 'Cliente')

    def test_empty_unreferenced_draft_can_be_deleted(self):
        bid = self.budget('B-LIBRE')
        self.assertEqual(self.store.delete_draft_budget(bid), {'deleted': True})
        with self.assertRaises(ValueError):
            self.store.budget(bid)
        event = self.store.db.execute('SELECT account,detail FROM audit WHERE event=? ORDER BY id DESC LIMIT 1',
                                      ('eliminar borrador de presupuesto',)).fetchone()
        self.assertEqual((event['account'], event['detail']), ('editor', str(bid)))

    def test_drafts_with_lines_or_project_are_preserved(self):
        lines = self.budget('B-LINEAS')
        self.store.add_line(lines, self.store.items()[0]['id'], '1')
        project = self.store.create_project('Proyecto existente')
        assigned = self.budget('B-ASIGNADO')
        self.store.assign_project_budget(project, assigned)
        for bid in (lines, assigned):
            with self.assertRaisesRegex(ValueError, 'dependencias'):
                self.store.delete_draft_budget(bid)
            self.assertEqual(self.store.budget(bid)['status'], 'En elaboración')

    def test_issued_budget_and_pdf_are_never_removed(self):
        bid = self.budget('B-EMITIDO')
        self.store.add_line(bid, self.store.items()[0]['id'], '1')
        self.store.issue(bid)
        pdf = self.store.document_bytes(bid, b'%PDF-synthetic')
        with self.assertRaisesRegex(ValueError, 'borradores'):
            self.store.delete_draft_budget(bid)
        self.assertEqual(self.store.document_bytes(bid), pdf)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaBudgetDeletionTests(BudgetDeletionTests):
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
        initial.login('editor', 'testing-password-2026')
        initial.seed_demo()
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
