import json
import os
import secrets
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from admin_totp import enroll, totp
from api_server import create_app, state_connection
from core import Store
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from server_backup import backup
from test_database_cleanup import drop_created_database

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from revoke_all_sessions import revoke_sessions


class RecoverySessionRevocationCases:
    def prepare(self, root, data):
        return None

    def recover(self, root):
        pass

    def test_recovery_revokes_tokens_but_keeps_second_factor_and_security_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / 'business.sqlite3'
            state = root / 'estado # previo.sqlite3'
            password = secrets.token_urlsafe(24)
            credentials = {'name': 'fixture_owner', 'password': password}
            with closing(Store(data)) as store:
                store.initialize_owner(credentials['name'], password)
            store_factory = self.prepare(root, data)
            cipher = Fernet(Fernet.generate_key())
            secret = secrets.token_bytes(20)
            clock = 600_000

            def api():
                return TestClient(create_app(data, state, clock=lambda: clock, totp_cipher=cipher,
                                             store_factory=store_factory),
                                  base_url='http://localhost')

            def login(client, code):
                return client.post('/v1/login', json={**credentials, 'second_factor': code})

            def role(client, token):
                return client.post('/v1/call', headers={'Authorization': 'Bearer ' + token}, json={'method': 'role'})

            with api() as previous:
                with state_connection(state) as db:
                    codes = enroll(db, cipher, credentials['name'], secret, clock // 30 - 1)
                    db.execute('UPDATE session_settings SET idle_seconds=600 WHERE id=1')
                    db.execute("INSERT INTO ip_attempts VALUES('192.0.2.1', 2, 600300)")
                tokens = []
                for code in (totp(secret, clock // 30), codes[0]):
                    response = login(previous, code)
                    self.assertEqual(response.status_code, 200)
                    tokens.append(response.json()['token'])
                    self.assertEqual(role(previous, tokens[-1]).status_code, 200)

            self.recover(root)
            self.assertEqual(revoke_sessions(state), 2)
            self.assertEqual(revoke_sessions(state), 0)
            with state_connection(state) as db:
                self.assertEqual(db.execute('SELECT last_step FROM administrative_totp').fetchone(), (clock // 30,))
                self.assertEqual(db.execute('SELECT failures, until FROM ip_attempts').fetchone(), (2, 600300))

            clock += 61
            with api() as restored:
                for token in tokens:
                    self.assertEqual(role(restored, token).status_code, 401)
                self.assertEqual(login(restored, codes[0]).status_code, 401)
                current = login(restored, totp(secret, clock // 30))
                self.assertEqual(current.status_code, 200)
                self.assertEqual(current.json()['idle_timeout'], 600)
                self.assertEqual(role(restored, current.json()['token']).status_code, 200)

class RecoverySessionRevocationTests(RecoverySessionRevocationCases, unittest.TestCase):
    def test_does_not_create_a_file_or_touch_an_unrelated_sqlite_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ordinary.sqlite3'
            with self.assertRaises(sqlite3.OperationalError):
                revoke_sessions(path)
            self.assertFalse(path.exists())
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE sessions(digest, account, expires)')
                db.execute("INSERT INTO sessions VALUES('fixture', 'ordinary', 1)")
            with self.assertRaises(ValueError):
                revoke_sessions(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM sessions').fetchone(), (1,))


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaRecoverySessionRevocationTests(RecoverySessionRevocationCases, unittest.TestCase):
    def empty_database(self):
        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_session_restore_' + token
        with closing(Connection(dict(config, database=None))) as admin:
            admin.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        self.addCleanup(drop_created_database, config.copy(), 'session_restore', token)
        return config

    def prepare(self, root, data):
        self.database = self.empty_database()
        migrate(data, self.database, root / 'initial.json')
        return lambda: MariaStore(self.database, root / 'cache')

    def recover(self, root):
        snapshot = backup(self.database, root / 'scheduled')
        target = self.empty_database()
        migrate(snapshot, target, root / 'restore.json')
        self.database = target
