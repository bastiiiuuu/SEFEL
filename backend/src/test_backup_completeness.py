import hashlib
import json
import os
import secrets
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core import Store
from maria_store import Connection
from migrate_to_maria import migrate
from server_backup import backup


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class BackupCompletenessTests(unittest.TestCase):
    def test_backup_rejects_schema_six_missing_mandatory_table(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        config['database'] = 'sefel_test_backup_' + secrets.token_hex(8)
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            with closing(Connection(config)) as connection:
                connection.execute('RENAME TABLE project_assignments TO audit_hidden_assignments')
                try:
                    with self.assertRaisesRegex(ValueError, 'project_assignments'):
                        backup(config, destination)
                    self.assertEqual(list(destination.iterdir()), [])
                finally:
                    connection.execute('RENAME TABLE audit_hidden_assignments TO project_assignments')
            snapshot = backup(config, destination)
            expected = snapshot.with_suffix('.sha256').read_text(encoding='ascii')
            self.assertEqual(hashlib.sha256(snapshot.read_bytes()).hexdigest(), expected)
