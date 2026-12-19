import hashlib
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backup_exports import sanitize_business_backup
from core import PROJECT_STATES, Store
from maria_store import MariaStore
from migrate_to_maria import migrate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_snapshot import audit


class ProjectLogCases:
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
            source.db.execute(
                'INSERT INTO worker_enrollment(rut,state,expires,first_name,last_name,account,authorized_by,created_at) '
                'VALUES(?,?,?,?,?,?,?,?)',
                ('11111111-1','active',0,'Ana','Pérez','site','manager','2026-11-24T00:00:00+00:00'),
            )
        source.actor = 'manager'
        source.seed_demo()
        self.projects = []
        for code in ('LOG-A', 'LOG-B'):
            bid = source.save_budget(code, '2026-11-24', code, 'Cliente sintético')
            source.add_line(bid, source.items()[0]['id'], '1')
            source.issue(bid)
            source.document_bytes(bid, b'%PDF-test-immutable')
            source.mark_sent(bid)
            self.projects.append(source.projects()[0]['id'])
        self.store = self.open_store(source)
        self.store.actor = 'manager'

    def test_scope_attribution_and_cursor_pagination(self):
        store = self.store
        pid, other = self.projects
        first = store.add_project_log_entry(pid, 'Primera observación')
        store.add_project_log_entry(other, 'Otra obra')
        with store.db:
            store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'site'))
        store.actor = 'site'
        second = store.add_project_log_entry(pid, ' Informe de terreno\r\nSegunda línea ')
        newest, = store.project_log(pid, limit=1)
        self.assertEqual((newest['id'], newest['project_id'], newest['author']), (second, pid, 'Ana Pérez'))
        self.assertEqual(newest['body'], 'Informe de terreno\nSegunda línea')
        self.assertEqual(datetime.fromisoformat(newest['created_at']).utcoffset(), timedelta(0))
        self.assertEqual([row['id'] for row in store.project_log(pid, before_id=second)], [first])
        with self.assertRaises(PermissionError):
            store.project_log(other)
        with self.assertRaises(PermissionError):
            store.add_project_log_entry(other, 'Sin asignación')
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'site'))
            store.db.execute('UPDATE worker_enrollment SET first_name=? WHERE account=?', ('Nombre nuevo', 'site'))
        with self.assertRaises(PermissionError):
            store.project_log(pid)
        with self.assertRaises(PermissionError):
            store.add_project_log_entry(pid, 'Asignación revocada')
        store.actor = 'technical'
        with self.assertRaises(PermissionError):
            store.project_log(pid)
        with self.assertRaises(PermissionError):
            store.add_project_log_entry(pid, 'Perfil técnico')
        store.actor = 'manager'
        self.assertEqual(store.project_log(pid)[0]['author'], 'Ana Pérez')

    def test_page_cursor_uses_positive_signed_64_bit_ids(self):
        store = self.store
        pid = self.projects[0]
        entry = store.add_project_log_entry(pid, 'Observación de ensayo')
        self.assertEqual([row['id'] for row in store.project_log(pid, before_id=2**63 - 1)], [entry])
        self.assertEqual(store.project_log(pid, before_id=entry), [])
        for cursor in (0, -1, True, '2', 2**63):
            with self.subTest(cursor=cursor), self.assertRaisesRegex(ValueError, 'cursor'):
                store.project_log(pid, before_id=cursor)

    def test_authorship_distinguishes_workers_with_the_same_display_name(self):
        store = self.store
        pid = self.projects[0]
        with store.db:
            store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)",
                             ('site_other', b'0', b'0', 1000, 'Jefe de Terreno'))
            store.db.execute(
                'INSERT INTO worker_enrollment(rut,state,expires,first_name,last_name,account,authorized_by,created_at) '
                'VALUES(?,?,?,?,?,?,?,?)',
                ('22222222-2', 'active', 0, 'Ana', 'Pérez', 'site_other', 'manager',
                 '2026-11-24T00:00:00+00:00'),
            )
            for account in ('site', 'site_other'):
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, account))

        store.actor = 'site'
        first = store.add_project_log_entry(pid, 'Primera observación')
        store.actor = 'site_other'
        second = store.add_project_log_entry(pid, 'Segunda observación')
        with store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'site'))
            store.db.execute('UPDATE worker_enrollment SET first_name=? WHERE account=?', ('Nombre nuevo', 'site'))
        store.actor = 'manager'
        observations = store.project_log(pid)
        self.assertEqual([(entry['id'], entry['author']) for entry in observations],
                         [(second, 'Ana Pérez'), (first, 'Ana Pérez')])
        persisted = store.rows('SELECT id,author_account FROM project_log_entries WHERE project_id=? ORDER BY id', (pid,))
        self.assertEqual([(row['id'], row['author_account']) for row in persisted],
                         [(first, 'site'), (second, 'site_other')])

    def test_finalized_history_is_readable_and_append_only(self):
        store = self.store
        pid = self.projects[0]
        eid = store.add_project_log_entry(pid, 'Entrega registrada')
        with store.db:store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
        for state in PROJECT_STATES[1:]:
            store.advance_project(pid, state)
        with self.assertRaisesRegex(ValueError, 'solo lectura'):
            store.add_project_log_entry(pid, 'Entrega actualizada')
        for statement in ('UPDATE project_log_entries SET body=\'Cambio\' WHERE id=?',
                          'DELETE FROM project_log_entries WHERE id=?'):
            with self.assertRaisesRegex((sqlite3.IntegrityError, ValueError), 'inmutable'):
                with store.db:
                    store.db.execute(statement, (eid,))
        self.assertEqual(store.project_log(pid)[0]['body'], 'Entrega registrada')

    def test_bad_input_or_failed_audit_creates_no_entry(self):
        pid = self.projects[0]
        for body in ('  ', 'a' * 1001, 'texto\x00con control', None):
            with self.subTest(body=repr(body)[:25]), self.assertRaises(ValueError):
                self.store.add_project_log_entry(pid, body)
        for kwargs in ({'before_id': 0}, {'limit': 101}, {'limit': True}):
            with self.assertRaises(ValueError):
                self.store.project_log(pid, **kwargs)
        with patch.object(self.store, 'event', side_effect=RuntimeError('Fallo de auditoría simulado')):
            with self.assertRaises(RuntimeError):
                self.store.add_project_log_entry(pid, 'Lote sin registro de auditoría')
        self.assertEqual(self.store.project_log(pid), [])


class SQLiteProjectLogTests(ProjectLogCases, unittest.TestCase):
    def open_store(self, source):
        with source.db:
            source.db.execute('DROP TABLE project_log_entries')
        upgraded = Store(source.path)
        self.addCleanup(upgraded.close)
        return upgraded


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaProjectLogTests(ProjectLogCases, unittest.TestCase):
    def new_database(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_log_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'log', token)
        return config

    def open_store(self, source):
        self.config = self.new_database()
        migrate(source.path, self.config, self.root / 'migration.json')
        store = MariaStore(self.config, self.root / 'cache')
        self.addCleanup(store.close)
        return store

    def test_restore_rejects_invalid_project_log_before_creating_tables(self):
        import pymysql

        pid = self.projects[0]
        cases = (
            ('body', 'manager', '2026-11-24T00:00:00+00:00', '   '),
            ('created_at', 'manager', '2026-02-30T00:00:00+00:00', 'Observación'),
            ('offset', 'manager', '2026-11-24T00:00:00-03:00', 'Observación'),
            ('author', '   ', '2026-11-24T00:00:00+00:00', 'Observación'),
        )
        for label, author, created_at, body in cases:
            with self.subTest(label=label):
                snapshot = self.root / f'invalid-{label}.sqlite3'
                self.store.backup(snapshot)
                with closing(sqlite3.connect(snapshot)) as source, source:
                    source.execute(
                        'INSERT INTO project_log_entries(project_id,author,created_at,body) VALUES(?,?,?,?)',
                        (pid, author, created_at, body),
                    )
                    self.assertEqual(source.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

                with snapshot.open('rb') as source:
                    before = hashlib.file_digest(source, 'sha256').hexdigest()
                self.assertEqual(audit(snapshot)['errors'], {'project_log_entry_invalid': 1})
                with snapshot.open('rb') as source:
                    self.assertEqual(hashlib.file_digest(source, 'sha256').hexdigest(), before)

                target = self.new_database()
                report = self.root / f'restore-{label}.json'
                with self.assertRaisesRegex(ValueError, 'bitácora'):
                    migrate(snapshot, target, report)
                self.assertFalse(report.exists())
                with closing(pymysql.connect(**target)) as connection, connection.cursor() as cursor:
                    cursor.execute('SHOW TABLES')
                    self.assertEqual(cursor.fetchall(), ())

    def test_additive_migration_can_be_reapplied_and_backup_restores_history(self):
        store = self.store
        pid = self.projects[0]
        with store.db:
            store.db.execute('DROP TABLE project_log_entries')
        database = Path(__file__).resolve().parents[2] / 'database'
        for statement in (database / '004_project_log.sql').read_text(encoding='utf-8').split(';'):
            if statement.strip():
                store.db.execute(statement)
        original = store.cost_summary(pid)
        store.db.execute('INSERT INTO project_log_entries(project_id,author,created_at,body) VALUES(?,?,?,?)',
                         (pid, 'Nombre histórico', '2026-11-24T00:00:00+00:00', 'Observación anterior'))
        history = store.project_log(pid)
        migration = (database / '014_project_log_author_account.sql').read_text(encoding='utf-8')
        for _ in range(2):
            store.db.execute(migration)
            self.assertEqual(store.cost_summary(pid), original)
            self.assertEqual(store.project_log(pid), history)
        store.add_project_log_entry(pid, 'Trabajos revisados')
        expected = store.project_log(pid)
        backup = self.root / 'backup.sqlite3'
        store.backup(backup)
        diagnosis = audit(backup)
        self.assertIn('project_log', diagnosis['checked_optional_groups'])
        self.assertEqual(diagnosis['errors'], {})
        restored = Store(backup)
        self.addCleanup(restored.close)
        restored.actor = 'manager'
        self.assertEqual(restored.project_log(pid), expected)
        self.assertEqual(restored.cost_summary(pid), original)
        self.assertEqual(restored.db.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertEqual([row['author_account'] for row in restored.rows(
            'SELECT author_account FROM project_log_entries ORDER BY id')], [None, 'manager'])

        target = self.new_database()
        migrate(backup, target, self.root / 'restore-new.json')
        with closing(MariaStore(target, self.root / 'cache-new')) as central:
            central.actor = 'manager'
            self.assertEqual(central.project_log(pid), expected)
            self.assertEqual([row['author_account'] for row in central.rows(
                'SELECT author_account FROM project_log_entries ORDER BY id')], [None, 'manager'])

        legacy = self.root / 'backup-pre-014.sqlite3'
        legacy.write_bytes(backup.read_bytes())
        with closing(sqlite3.connect(legacy)) as sqlite, sqlite:
            sqlite.execute('ALTER TABLE project_log_entries DROP COLUMN author_account')
        old_target = self.new_database()
        migrate(legacy, old_target, self.root / 'restore-legacy.json')
        with closing(MariaStore(old_target, self.root / 'cache-legacy')) as central:
            central.actor = 'manager'
            self.assertEqual(central.project_log(pid), expected)
            self.assertEqual([row['author_account'] for row in central.rows(
                'SELECT author_account FROM project_log_entries ORDER BY id')], [None, None])
        business = self.root / 'backup-empresarial.sqlite3'
        business.write_bytes(backup.read_bytes())
        sanitize_business_backup(business)
        with closing(sqlite3.connect(business)) as sanitized:
            self.assertEqual(sanitized.execute(
                'SELECT author,author_account FROM project_log_entries ORDER BY id'
            ).fetchall(), [('Nombre histórico', None), ('manager', None)])
            self.assertEqual(sanitized.execute('SELECT COUNT(*) FROM users').fetchone()[0], 0)
            with self.assertRaisesRegex(sqlite3.IntegrityError, 'inmutable'), sanitized:
                sanitized.execute("UPDATE project_log_entries SET body='Otro texto'")

        with closing(Store(legacy)) as upgraded:
            upgraded.actor = 'manager'
            self.assertEqual(upgraded.project_log(pid), expected)
            self.assertEqual([row['author_account'] for row in upgraded.rows(
                'SELECT author_account FROM project_log_entries ORDER BY id')], [None, None])
