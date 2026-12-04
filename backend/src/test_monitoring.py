import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app
from core import Store


class MonitoringApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = Path(self.tmp.name) / 'data.sqlite3'
        self.state_path = Path(self.tmp.name) / 'state.sqlite3'
        store = Store(self.db_path)
        try:
            with patch('core.ITERATIONS', 1000):
                store.create_admin('admin', 'clave-ficticia-admin-2026')
                with store.db:
                    store.db.execute("UPDATE users SET role='Administrador' WHERE name='admin'")
                store.login('admin', 'clave-ficticia-admin-2026')
                store.create_account('mayor', 'clave-ficticia-mayor-2026', 'Cargo Mayor')
                store.create_account('terreno', 'clave-ficticia-terreno-26', 'Jefe de Terreno')
        finally:
            store.close()
        self.now = [10000.0]
        self.client = TestClient(
            create_app(self.db_path, self.state_path, clock=lambda: self.now[0]),
            base_url='http://localhost',
        )
        self.addCleanup(self.client.close)

    def login(self, name, password):
        resp = self.client.post('/v1/login', json={'name': name, 'password': password})
        self.assertEqual(resp.status_code, 200, resp.text)
        return {'Authorization': 'Bearer ' + resp.json()['token']}

    def test_system_metrics_permissions_and_absent_representation(self):
        self.assertEqual(
            self.client.post('/v1/call', json={'method': 'system_metrics'}).status_code,
            401,
        )
        mayor_h = self.login('mayor', 'clave-ficticia-mayor-2026')
        terreno_h = self.login('terreno', 'clave-ficticia-terreno-26')
        admin_h = self.login('admin', 'clave-ficticia-admin-2026')

        self.assertEqual(
            self.client.post('/v1/call', headers=mayor_h, json={'method': 'system_metrics'}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post('/v1/call', headers=terreno_h, json={'method': 'system_metrics'}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics', 'args': [1]}).status_code,
            422,
        )

        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': ''}):
            res = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data['service']['status'], 'available')
        self.assertEqual(data['service']['engine'], 'sqlite')
        self.assertEqual(data['database']['users'], 3)
        self.assertEqual(data['database']['pending_workers'], 0)
        for commercial_key in ('draft_budgets', 'issued_budgets', 'projects'):
            self.assertNotIn(commercial_key, data['database'])
        self.assertEqual(data['sessions']['active_sessions'], 3)
        self.assertEqual(data['backup']['status'], 'unavailable')
        self.assertEqual(data['host_resources']['status'], 'unavailable')

        with closing(sqlite3.connect(self.state_path)) as state, state:
            state.execute(
                "UPDATE sessions SET absolute_expires=? WHERE account='mayor'",
                (self.now[0],),
            )
        metrics = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
        sessions = self.client.post('/v1/call', headers=admin_h, json={'method': 'active_sessions'})
        self.assertEqual(metrics.status_code, 200, metrics.text)
        self.assertEqual(sessions.status_code, 200, sessions.text)
        self.assertEqual(metrics.json()['sessions']['active_sessions'], 2)
        self.assertEqual({row['account'] for row in sessions.json()}, {'admin', 'terreno'})

        # Con directorio de respaldos legible
        bdir = Path(self.tmp.name) / 'backups'
        bdir.mkdir()
        snap = bdir / 'SEFEL-20261203T160000Z.sqlite3'
        snap.write_bytes(b'SQLite format 3\x00')
        snap.with_suffix('.sha256').write_text('abc', encoding='ascii')
        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': str(bdir)}):
            res2 = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
        self.assertEqual(res2.status_code, 200)
        binfo = res2.json()['backup']
        self.assertEqual(binfo['status'], 'available')
        self.assertEqual(binfo['latest_file'], snap.name)
        self.assertTrue(binfo['sha256_present'])


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaMonitoringApiTests(unittest.TestCase):
    def test_system_metrics_on_mariadb(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        config['database'] = 'sefel_test_mon_' + secrets.token_hex(6)
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / 'source.sqlite3'
            state_path = root / 'state.sqlite3'
            store = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    store.create_admin('admin', 'clave-ficticia-admin-2026')
                    with store.db:
                        store.db.execute("UPDATE users SET role='Administrador' WHERE name='admin'")
            finally:
                store.close()
            migrate(db_path, config, root / 'migration.json')
            app = create_app(db_path, state_path, store_factory=lambda: MariaStore(config, root / 'cache'),
                             trusted_hosts=('testserver',))
            with TestClient(app) as client:
                token = client.post('/v1/login', json={'name': 'admin', 'password': 'clave-ficticia-admin-2026'}).json()['token']
                res = client.post('/v1/call', headers={'Authorization': 'Bearer ' + token},
                                  json={'method': 'system_metrics'})
                self.assertEqual(res.status_code, 200, res.text)
                data = res.json()
                self.assertEqual(data['service']['engine'], 'mariadb')
                self.assertEqual(data['database']['users'], 1)
                self.assertNotIn('projects', data['database'])


if __name__ == '__main__':
    unittest.main()
