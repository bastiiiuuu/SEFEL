import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app
from backup_exports import sanitize_business_backup
from core import Store


class PerformanceAndBackupTests(unittest.TestCase):
    def test_sanitized_backup_excludes_credentials_and_restores_business_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / 'source.sqlite3'
            backup_path = root / 'business-backup.sqlite3'
            store = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    store.initialize_owner('propietario', 'clave-ficticia-propietario')
                    store.actor = 'propietario'
                    store.seed_demo()
                    with store.db:
                        store.event('evento_sensible', detail='dato interno')
                expected_resources = len(store.resources())
                expected_budgets = len(store.budgets())
                store.backup(backup_path)
            finally:
                store.close()

            sanitize_business_backup(backup_path)
            check = sqlite3.connect(backup_path)
            try:
                self.assertEqual(check.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                self.assertEqual(check.execute('PRAGMA foreign_key_check').fetchall(), [])
                for sensitive in ('users', 'installation_owner', 'worker_enrollment', 'project_assignments', 'audit'):
                    self.assertEqual(check.execute(f'SELECT COUNT(*) FROM {sensitive}').fetchone()[0], 0, sensitive)
            finally:
                check.close()

            restored = Store(backup_path)
            try:
                self.assertEqual(restored.db.execute('SELECT COUNT(*) FROM resources').fetchone()[0], expected_resources)
                self.assertEqual(restored.db.execute('SELECT COUNT(*) FROM budgets').fetchone()[0], expected_budgets)
            finally:
                restored.close()

    def test_concurrent_multiuser_reads_and_revisioned_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / 'load.sqlite3'
            state_path = root / 'sessions.sqlite3'
            store = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    store.create_admin('manager', 'clave-ficticia-manager-26')
                    store.login('manager', 'clave-ficticia-manager-26')
                    store.seed_demo()
            finally:
                store.close()

            app = create_app(db_path, state_path, trusted_hosts=('testserver',))
            with TestClient(app) as client:
                tokens = []
                for _ in range(3):
                    resp = client.post('/v1/login', json={'name': 'manager', 'password': 'clave-ficticia-manager-26'})
                    self.assertEqual(resp.status_code, 200)
                    tokens.append({'Authorization': 'Bearer ' + resp.json()['token']})

                def read_task(idx):
                    hdr = tokens[idx % len(tokens)]
                    method = ('resources', 'items', 'budget_summaries', 'projects', 'active_project_financials')[idx % 5]
                    return client.post('/v1/call', headers=hdr, json={'method': method}).status_code

                with ThreadPoolExecutor(max_workers=10) as pool:
                    statuses = list(pool.map(read_task, range(30)))
                self.assertTrue(all(code == 200 for code in statuses), statuses)

                rev = client.post('/v1/call', headers=tokens[0], json={'method': 'revision'}).headers['X-SEFEL-Revision']
                write_res = client.post(
                    '/v1/call',
                    headers={**tokens[0], 'If-Match': rev},
                    json={'method': 'save_resource', 'args': ['LOAD-1', 'Recurso carga', 'Material', 'un', '500']},
                )
                self.assertEqual(write_res.status_code, 200, write_res.text)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaPerformanceAndBackupTests(unittest.TestCase):
    def test_mariadb_server_backup_and_concurrent_reads(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate
        from server_backup import backup as scheduled_backup

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_perf_' + token
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()

        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'perf', token)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / 'source.sqlite3'
            state_path = root / 'sessions.sqlite3'
            store = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    store.create_admin('manager', 'clave-ficticia-manager-26')
                    store.login('manager', 'clave-ficticia-manager-26')
                    store.seed_demo()
            finally:
                store.close()
            migrate(db_path, config, root / 'migration.json')

            snap_path = scheduled_backup(config, root / 'scheduled')
            digest = snap_path.with_suffix('.sha256').read_text(encoding='ascii').strip()
            self.assertEqual(hashlib.sha256(snap_path.read_bytes()).hexdigest(), digest)

            app = create_app(db_path, state_path, store_factory=lambda: MariaStore(config, root / 'cache'),
                             trusted_hosts=('testserver',))
            with TestClient(app) as client:
                token = {'Authorization': 'Bearer ' + client.post('/v1/login', json={'name': 'manager', 'password': 'clave-ficticia-manager-26'}).json()['token']}
                with ThreadPoolExecutor(max_workers=10) as pool:
                    statuses = list(pool.map(
                        lambda i: client.post('/v1/call', headers=token,
                                              json={'method': ('resources', 'items', 'budget_summaries')[i % 3]}).status_code,
                        range(30),
                    ))
                self.assertTrue(all(code == 200 for code in statuses), statuses)
                rev = client.post('/v1/call', headers=token, json={'method': 'revision'}).headers['X-SEFEL-Revision']
                write_res = client.post('/v1/call', headers={**token, 'If-Match': rev},
                                        json={'method': 'save_resource', 'args': ['MLOAD-1', 'Recurso MariaDB', 'Material', 'un', '500']})
                self.assertEqual(write_res.status_code, 200, write_res.text)


if __name__ == '__main__':
    unittest.main()
