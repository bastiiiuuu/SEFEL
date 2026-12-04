import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pymysql

from core import Store
from maria_store import Connection
from migrate_to_maria import migrate
from provision_maria import provision


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MigrationArtifactTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        self.config['database'] = 'sefel_test_artifact_' + secrets.token_hex(6)

    def admin(self):
        return pymysql.connect(host=self.config['host'], port=self.config['port'], user=self.config['user'],
                               password=self.config['password'], autocommit=True)

    def empty_database(self):
        with closing(self.admin()) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{self.config['database']}`")
        return dict(self.config)

    def test_restore_verifies_destination_with_streamed_rows(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origen.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa sintética')")

            read = Connection.stream_rows
            with patch.object(Connection, 'stream_rows', autospec=True, side_effect=read) as streamed:
                report = migrate(source, config, root / 'restore.json')
            self.assertEqual({call.args[1] for call in streamed.call_args_list},
                             {f'SELECT * FROM `{name}`' for name in report['tables']})
            self.assertEqual(report['tables']['company']['count'], 1)
            self.assertTrue(report['tables']['company']['matched'])

    def test_rejects_report_paths_that_are_already_occupied(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origen.sqlite3'
            with closing(Store(source)):
                pass
            original = source.read_bytes()
            existing = root / 'informe-anterior.json'
            existing.write_text('informe anterior', encoding='utf-8')
            for occupied in (source, existing):
                with self.subTest(file=occupied.name), self.assertRaises(FileExistsError):
                    migrate(source, config, occupied)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(existing.read_text(encoding='utf-8'), 'informe anterior')
            self.assertEqual(list(root.glob('*-antes-mariadb-*.sqlite3')), [])

            incomplete = root / 'informe-fallido.json'
            invalid = root / 'no-es-sqlite.db'
            invalid.write_text('archivo de prueba', encoding='utf-8')
            with self.assertRaises(sqlite3.DatabaseError):
                migrate(invalid, config, incomplete)
            self.assertFalse(incomplete.exists())
            with closing(Connection(config)) as db:
                self.assertFalse(db.execute('SHOW TABLES').fetchall())

    def test_preserves_both_source_backups_when_the_timestamp_matches(self):
        first = self.empty_database()
        self.config['database'] += '_second'
        second = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # SQLite needs URI escaping for punctuation in directory and file names.
            source = root / 'fuente # 100%.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id, name) VALUES(1, 'Primer estado')")

            with patch('migrate_to_maria.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 4, 10, 0, 0, tzinfo=timezone.utc)
                migrate(source, first, root / 'uno.json')
                previous, = root.glob('*-antes-mariadb-*.sqlite3')
                original = previous.read_bytes()
                with closing(Store(source)) as store, store.db:
                    store.db.execute("UPDATE company SET name='Segundo estado' WHERE id=1")
                migrate(source, second, root / 'dos.json')
            self.assertEqual(previous.read_bytes(), original)
            copies = list(root.glob('*-antes-mariadb-*.sqlite3'))
            self.assertEqual(len(copies), 2)
            names = set()
            for path in copies:
                with closing(sqlite3.connect(path)) as copy:
                    names.add(copy.execute('SELECT name FROM company WHERE id=1').fetchone()[0])
            self.assertEqual(names, {'Primer estado', 'Segundo estado'})

    def test_provision_rejects_conflicting_files_before_creating_a_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'fuente.sqlite3'
            with closing(Store(source)):
                pass
            runtime = root / 'entorno.json'
            for path in (source, runtime):
                with self.subTest(file=path.name), self.assertRaises(FileExistsError):
                    provision(source, self.config, self.config['database'], runtime, path)
                self.assertFalse(runtime.exists())
            with closing(self.admin()) as admin, admin.cursor() as cursor:
                cursor.execute('SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s',
                               (self.config['database'],))
                self.assertIsNone(cursor.fetchone())
