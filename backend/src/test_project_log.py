import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from core import PROJECT_STATES, Store
from maria_store import MariaStore
from migrate_to_maria import migrate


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

    def test_finalized_history_is_readable_and_append_only(self):
        store = self.store
        pid = self.projects[0]
        eid = store.add_project_log_entry(pid, 'Entrega registrada')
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
    def open_store(self, source):
        import pymysql

        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        self.config['database'] = 'sefel_test_log_' + secrets.token_hex(8)
        connection = pymysql.connect(host=self.config['host'], port=self.config['port'], user=self.config['user'],
                                     password=self.config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{self.config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        migrate(source.path, self.config, self.root / 'migration.json')
        store = MariaStore(self.config, self.root / 'cache')
        self.addCleanup(store.close)
        return store

    def test_additive_migration_can_be_reapplied_and_backup_restores_history(self):
        store = self.store
        pid = self.projects[0]
        with store.db:
            store.db.execute('DROP TABLE project_log_entries')
        migration = Path(__file__).resolve().parents[2] / 'database' / '004_project_log.sql'
        statements = [statement.strip() for statement in migration.read_text(encoding='utf-8').split(';')
                      if statement.strip()]
        original = store.cost_summary(pid)
        expected = None
        for _ in range(2):
            for statement in statements:
                store.db.execute(statement)
            self.assertEqual(store.cost_summary(pid), original)
            if expected is None:
                store.add_project_log_entry(pid, 'Trabajos revisados')
                expected = store.project_log(pid)
            self.assertEqual(store.project_log(pid), expected)
        backup = self.root / 'backup.sqlite3'
        store.backup(backup)
        restored = Store(backup)
        self.addCleanup(restored.close)
        restored.actor = 'manager'
        self.assertEqual(restored.project_log(pid), expected)
        self.assertEqual(restored.cost_summary(pid), original)
        self.assertEqual(restored.db.execute('PRAGMA foreign_key_check').fetchall(), [])
