import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pymysql
from fastapi.testclient import TestClient

from api_server import create_app
from core import Store
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from password_recovery import INVALID_RESET, RESET_TTL_SECONDS, issue_password_reset, redeem_password_reset
from server_backup import backup


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class PasswordRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.owner_password = secrets.token_urlsafe(24)
        self.old_password = secrets.token_urlsafe(24)
        self.new_password = secrets.token_urlsafe(24)
        self.rut = '12.345.678-5'
        self.admin_rut = '6-K'
        source = self.root / 'seed.sqlite3'
        with closing(Store(source)) as store:
            store.initialize_owner('fixture_owner', self.owner_password)
            store.login('fixture_owner', self.owner_password)
            for rut, role in ((self.rut, 'Jefe de Terreno'), (self.admin_rut, 'Administrador')):
                store.submit_worker(rut, None, 'Persona', 'Ensayo', 'ensayo@example.test', self.old_password)
                worker = store.worker_records()[0]['id']
                info = store.review_worker(worker, 'approve', role)
                if rut == self.rut:
                    self.worker, self.account = worker, info['account']
                else:
                    self.admin_worker = worker

        self.database = self.empty_database()
        migrate(source, self.database, self.root / 'import.json')
        self.install_recovery(self.database)

    def empty_database(self):
        token = secrets.token_hex(6)
        config = dict(self.config, database='sefel_test_password_reset_' + token)
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}`")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'password_reset', token)
        return config

    def install_recovery(self, config):
        script = Path(__file__).resolve().parents[2] / 'database/013_worker_password_resets.sql'
        with closing(Connection(config)) as db:
            db.execute(script.read_text(encoding='utf-8'))

    def open_store(self):
        return MariaStore(self.database, self.root / 'cache')

    def test_http_reset_issues_authorized_code_and_revokes_existing_sessions(self):
        app = create_app(self.root / 'unused.sqlite3', self.root / 'api-sessions.sqlite3',
                         store_factory=self.open_store, trusted_hosts=('testserver',))
        with TestClient(app) as client:
            def login(name, password):
                return client.post('/v1/login', json={'name':name, 'password':password})
            owner_token = login('fixture_owner', self.owner_password).json()['token']
            worker_token = login(self.rut, self.old_password).json()['token']
            owner = {'Authorization':'Bearer ' + owner_token}
            worker = {'Authorization':'Bearer ' + worker_token}
            revision = client.post('/v1/call', headers=owner, json={'method':'role'}).headers['X-SEFEL-Revision']
            payload = {'method':'issue_password_reset', 'args':[self.worker]}
            technical_token = login(self.admin_rut, self.old_password).json()['token']
            technical = {'Authorization':'Bearer ' + technical_token}
            technical_revision = client.post('/v1/call', headers=technical, json={'method':'role'}).headers['X-SEFEL-Revision']
            self.assertEqual(client.post('/v1/call', headers={**technical,'If-Match':technical_revision}, json={'method':'issue_password_reset','args':[self.admin_worker]}).status_code, 403)
            revision = client.post('/v1/call', headers=owner, json={'method':'role'}).headers['X-SEFEL-Revision']
            self.assertEqual(client.post('/v1/call', headers={**worker,'If-Match':revision}, json=payload).status_code, 403)
            revision = client.post('/v1/call', headers=owner, json={'method':'role'}).headers['X-SEFEL-Revision']
            issued = client.post('/v1/call', headers={**owner,'If-Match':revision}, json=payload)
            self.assertEqual(issued.status_code, 200, issued.text)
            code = issued.json()['code']
            reset = client.post('/v1/password-reset', json={'code':code,'new_password':self.new_password})
            self.assertEqual(reset.status_code, 200, reset.text)
            self.assertEqual(client.post('/v1/call', headers=worker, json={'method':'role'}).status_code, 401)
            self.assertEqual(login(self.rut, self.old_password).status_code, 401)
            self.assertEqual(login(self.rut, self.new_password).status_code, 200)
            self.assertEqual(client.post('/v1/password-reset', json={'code':code,'new_password':self.new_password}).status_code, 422)

    def test_http_reset_limits_attempts_and_preserves_owner_protection(self):
        app = create_app(self.root / 'unused.sqlite3', self.root / 'limited-sessions.sqlite3',
                         store_factory=self.open_store, trusted_hosts=('testserver',))
        with TestClient(app) as client:
            owner_token = client.post('/v1/login', json={'name':'fixture_owner', 'password':self.owner_password}).json()['token']
            headers = {'Authorization':'Bearer ' + owner_token}
            revision = client.post('/v1/call', headers=headers, json={'method':'role'}).headers['X-SEFEL-Revision']
            self.assertEqual(client.post('/v1/call', headers={**headers,'If-Match':revision}, json={'method':'issue_password_reset','args':[999999]}).status_code, 422)
            for _ in range(29):
                response = client.post('/v1/password-reset', json={'code':'x', 'new_password':self.new_password})
                self.assertEqual(response.status_code, 422)
            self.assertEqual(client.post('/v1/password-reset', json={'code':'x', 'new_password':self.new_password}).status_code, 429)

    def test_code_lifecycle_and_authority(self):
        with closing(self.open_store()) as store:
            store.login(self.rut, self.old_password)
            with self.assertRaises(PermissionError):
                issue_password_reset(store, self.worker)
            store.login(self.admin_rut, self.old_password)
            with self.assertRaises(PermissionError):
                issue_password_reset(store, self.admin_worker)
            initial = issue_password_reset(store, self.worker, clock=lambda: 100)
            replacement = issue_password_reset(store, self.worker, clock=lambda: 100)
            self.assertEqual(replacement['expires_at'], 100 + RESET_TTL_SECONDS)
            row = store.db.execute('SELECT code_digest FROM worker_password_resets').fetchone()
            self.assertEqual(row['code_digest'], hashlib.sha256(replacement['code'].encode('ascii')).digest())
            for entry, when in ((initial, 101), (replacement, replacement['expires_at'])):
                with self.assertRaisesRegex(ValueError, INVALID_RESET):
                    redeem_password_reset(store, entry['code'], self.new_password, clock=lambda: when)
            store.login('fixture_owner', self.owner_password)
            stale = issue_password_reset(store, self.worker, clock=lambda: 200)
            store.review_worker(self.worker, 'revoke_sessions')
            with self.assertRaisesRegex(ValueError, INVALID_RESET):
                redeem_password_reset(store, stale['code'], self.new_password, clock=lambda: 201)
            self.assertIsNotNone(issue_password_reset(store, self.admin_worker)['code'])

    def test_reset_consumes_only_once_and_revokes_existing_api_sessions(self):
        state = self.root / 'sessions.sqlite3'
        app = create_app(self.root / 'cache', state, store_factory=self.open_store)
        with TestClient(app, base_url='http://localhost') as client:
            def login(password):
                return client.post('/v1/login', json={'name': self.rut, 'password': password})

            prior = login(self.old_password)
            self.assertEqual(prior.status_code, 200)
            headers = {'Authorization': 'Bearer ' + prior.json()['token']}
            with closing(self.open_store()) as store:
                store.login('fixture_owner', self.owner_password)
                reset = issue_password_reset(store, self.worker)['code']
                previous_epoch = store.worker_epoch(self.account)
                with patch.object(store, 'event', side_effect=RuntimeError('fallo de ensayo')):
                    with self.assertRaises(RuntimeError):
                        redeem_password_reset(store, reset, self.new_password)
                self.assertEqual(store.worker_epoch(self.account), previous_epoch)

            def redeem():
                with closing(self.open_store()) as store:
                    try:
                        redeem_password_reset(store, reset, self.new_password)
                    except ValueError as exc:
                        self.assertEqual(str(exc), INVALID_RESET)
                        return False
                    return True

            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sorted(pool.map(lambda _: redeem(), range(2))), [False, True])
            self.assertEqual(client.post('/v1/call', headers=headers, json={'method': 'role'}).status_code, 401)
            self.assertEqual(login(self.old_password).status_code, 401)
            self.assertEqual(login(self.new_password).status_code, 200)
            with closing(self.open_store()) as store:
                self.assertEqual(store.worker_epoch(self.account), previous_epoch + 1)
                self.assertIsNone(store.db.execute('SELECT 1 FROM worker_password_resets').fetchone())

    def test_logical_restore_excludes_pending_codes(self):
        with closing(self.open_store()) as store:
            store.login('fixture_owner', self.owner_password)
            code = issue_password_reset(store, self.worker)['code']
        snapshot = backup(self.database, self.root / 'scheduled')
        with closing(sqlite3.connect(snapshot)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_schema WHERE name='worker_password_resets'").fetchone())
        restored = self.empty_database()
        migrate(snapshot, restored, self.root / 'restored.json')
        self.install_recovery(restored)
        with closing(MariaStore(restored, self.root / 'restored-cache')) as store:
            store.login('fixture_owner', self.owner_password)
            replacement = issue_password_reset(store, self.worker)['code']
        self.install_recovery(restored)

        app = create_app(self.root / 'unused.sqlite3', self.root / 'restored-sessions.sqlite3',
                         store_factory=lambda: MariaStore(restored, self.root / 'restored-cache'),
                         trusted_hosts=('testserver',))
        with TestClient(app) as client:
            def login(password):
                return client.post('/v1/login', json={'name': self.rut, 'password': password})

            worker = login(self.old_password)
            self.assertEqual(worker.status_code, 200)
            payload = {'code': code, 'new_password': self.new_password}
            self.assertEqual(client.post('/v1/password-reset', json=payload).status_code, 422)
            payload['code'] = replacement
            response = client.post('/v1/password-reset', json=payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {'reset': True})
            self.assertEqual(client.post('/v1/password-reset', json=payload).status_code, 422)
            headers = {'Authorization': 'Bearer ' + worker.json()['token']}
            self.assertEqual(client.post('/v1/call', headers=headers, json={'method': 'role'}).status_code, 401)
            self.assertEqual(login(self.old_password).status_code, 401)
            self.assertEqual(login(self.new_password).status_code, 200)
