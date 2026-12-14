import hashlib
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from core import Store
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from server_backup import backup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_snapshot import audit


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class BackupCompletenessTests(unittest.TestCase):
    def isolated_database(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_backup_' + token
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'backup', token)
        return config

    def test_backup_rejects_domain_tables_from_a_newer_schema_revision(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            with closing(Connection(config)) as connection:
                connection.execute('CREATE VIEW project_overview AS SELECT id FROM projects')
            previous = backup(config, destination)
            marker = previous.with_suffix('.sha256')
            expected = marker.read_text(encoding='ascii')

            with closing(Connection(config)) as connection:
                connection.execute('CREATE TABLE newer_project_ledger(id INT PRIMARY KEY, amount INT NOT NULL)')
                connection.execute('INSERT INTO newer_project_ledger VALUES(1,200)')

            with self.assertRaisesRegex(ValueError, 'newer_project_ledger'):
                backup(config, destination)
            self.assertEqual(set(destination.iterdir()), {previous, marker})
            self.assertEqual(marker.read_text(encoding='ascii'), expected)
            self.assertEqual(hashlib.sha256(previous.read_bytes()).hexdigest(), expected)
            with closing(Connection(config)) as connection:
                self.assertEqual(connection.execute('SELECT amount FROM newer_project_ledger').fetchone(),
                                 {'amount': 200})

    def test_backup_rejects_schema_six_missing_mandatory_table(self):
        config = self.isolated_database()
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

    def test_backup_rejects_missing_column_even_when_sqlite_has_default(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            previous = backup(config, destination)
            marker = previous.with_suffix('.sha256')
            expected = marker.read_text(encoding='ascii')
            with closing(Connection(config)) as connection:
                connection.execute('ALTER TABLE company DROP COLUMN phone')
            with self.assertRaisesRegex(ValueError, 'company.*phone'):
                backup(config, destination)
            self.assertEqual(set(destination.iterdir()), {previous, marker})
            self.assertEqual(hashlib.sha256(previous.read_bytes()).hexdigest(), expected)
            self.assertEqual(marker.read_text(encoding='ascii'), expected)

    def test_backup_rejects_unknown_column_without_publishing_snapshot(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            with closing(Connection(config)) as connection:
                connection.execute('ALTER TABLE company ADD COLUMN future_field VARCHAR(30)')
            with self.assertRaisesRegex(ValueError, 'company.*future_field'):
                backup(config, destination)
            self.assertEqual(list(destination.iterdir()), [])

    def test_failed_digest_keeps_previous_backup_and_does_not_audit_success(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'

            good = backup(config, destination)
            good_marker = good.with_suffix('.sha256')
            expected = good_marker.read_text(encoding='ascii')
            event_count = "SELECT COUNT(*) AS total FROM audit WHERE event='respaldo programado'"
            with closing(Connection(config)) as connection:
                self.assertEqual(connection.execute(event_count).fetchone()['total'], 1)

            with patch('server_backup.hashlib.file_digest', side_effect=OSError('fallo de lectura simulado')):
                with self.assertRaisesRegex(OSError, 'fallo de lectura'):
                    backup(config, destination)

            with closing(Connection(config)) as connection:
                self.assertEqual(connection.execute(event_count).fetchone()['total'], 1)
            self.assertEqual(set(destination.iterdir()), {good, good_marker})
            self.assertEqual(good_marker.read_text(encoding='ascii'), expected)
            self.assertEqual(hashlib.sha256(good.read_bytes()).hexdigest(), expected)

    def test_scheduled_backup_rejects_domain_errors_before_publishing(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migration.json')
            destination = root / 'scheduled'
            previous = backup(config, destination)
            marker = previous.with_suffix('.sha256')
            expected = marker.read_text(encoding='ascii')

            with closing(Connection(config)) as connection:
                connection.execute('INSERT INTO quote_validity_settings(id,days) VALUES(1,4000000)')

            with self.assertRaisesRegex(ValueError, 'configuración de vigencia inválida'):
                backup(config, destination)

            self.assertEqual(set(destination.iterdir()), {previous, marker})
            self.assertEqual(marker.read_text(encoding='ascii'), expected)
            self.assertEqual(hashlib.sha256(previous.read_bytes()).hexdigest(), expected)
            with closing(Connection(config)) as connection:
                result = connection.execute(
                    "SELECT COUNT(*) AS total FROM audit WHERE event='respaldo programado'"
                ).fetchone()
                self.assertEqual(result['total'], 1)
            diagnosis = audit(previous)
            self.assertEqual(diagnosis['errors'], {})
            self.assertIn('project_log', diagnosis['checked_optional_groups'])
            self.assertEqual(hashlib.sha256(previous.read_bytes()).hexdigest(), expected)
            migrate(previous, self.isolated_database(), root / 'restore.json')

    def test_reserved_digest_path_is_never_overwritten(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            destination.mkdir()
            instant = datetime(2026, 12, 4, tzinfo=timezone.utc)
            marker = destination / ('SEFEL-' + instant.strftime('%Y%m%dT%H%M%S%fZ') + '.sha256')
            marker.write_text('marca ya existente', encoding='ascii')
            with patch('server_backup.datetime') as timestamp:
                timestamp.now.return_value = instant
                with self.assertRaises(FileExistsError):
                    backup(config, destination)

            self.assertEqual(marker.read_text(encoding='ascii'), 'marca ya existente')
            self.assertEqual(list(destination.iterdir()), [marker])
            with closing(Connection(config)) as connection:
                total = connection.execute(
                    "SELECT COUNT(*) AS total FROM audit WHERE event='respaldo programado'"
                ).fetchone()['total']
                self.assertEqual(total, 0)

    def test_verified_backup_stays_restorable_if_audit_write_fails(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)):
                pass
            migrate(source, config, root / 'migrate.json')
            destination = root / 'scheduled'
            with patch.object(MariaStore, 'event', side_effect=OSError('auditoría no disponible')):
                with self.assertRaisesRegex(OSError, 'auditoría no disponible'):
                    backup(config, destination)

            snapshot, = destination.glob('*.sqlite3')
            expected = snapshot.with_suffix('.sha256').read_text(encoding='ascii')
            self.assertEqual(hashlib.sha256(snapshot.read_bytes()).hexdigest(), expected)
            restored_config = self.isolated_database()
            migrate(snapshot, restored_config, root / 'restore.json')
            with closing(Connection(restored_config)) as connection:
                self.assertEqual(connection.execute('SELECT schema_version FROM sefel_metadata').fetchone(),
                                 {'schema_version': 6})

    def test_backup_reads_budget_and_lines_from_the_same_snapshot(self):
        config = self.isolated_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.sqlite3'
            with closing(Store(source)) as store:
                store.create_admin('manager', secrets.token_urlsafe(20))
                store.actor = 'manager'
                store.seed_demo()
                budget_id = store.save_budget(None, '2026-12-04', 'Obra anterior', 'Cliente de ensayo')
                store.add_line(budget_id, store.items()[0]['id'], '1')
            migrate(source, config, root / 'migrate.json')

            with closing(Connection(config)) as writer:
                stream_rows = Connection.stream_rows

                def write_before_budget_copy(connection, query):
                    if query == 'SELECT * FROM budgets':
                        with writer:
                            writer.execute('UPDATE budgets SET project=? WHERE id=?', ('Obra actual', budget_id))
                            writer.execute('UPDATE budget_lines SET quantity=? WHERE budget_id=?', ('2', budget_id))
                    return stream_rows(connection, query)

                query = ('SELECT b.project, l.quantity FROM budgets b '
                         'JOIN budget_lines l ON l.budget_id=b.id WHERE b.id=?')
                with patch.object(Connection, 'stream_rows', write_before_budget_copy):
                    snapshot = backup(config, root / 'scheduled')
                self.assertEqual(writer.execute(query, (budget_id,)).fetchone(),
                                 {'project': 'Obra actual', 'quantity': '2'})

            with closing(sqlite3.connect(snapshot)) as restored:
                self.assertEqual(restored.execute(query, (budget_id,)).fetchone(), ('Obra anterior', '1'))
                self.assertIsNone(restored.execute('PRAGMA foreign_key_check').fetchone())

            restored_config = self.isolated_database()
            migrate(snapshot, restored_config, root / 'restore.json')
            with closing(Connection(restored_config)) as restored:
                self.assertEqual(restored.execute(query, (budget_id,)).fetchone(),
                                 {'project': 'Obra anterior', 'quantity': '1'})
