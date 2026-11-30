import json
import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app
from core import Store
from workers import normalize_rut


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        store = Store(self.path)
        try:
            with patch('core.ITERATIONS', 1000):
                store.initialize_owner('propietario', 'clave-ficticia-propietario')
            self.assertEqual(store.db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)
            with self.assertRaises(ValueError):
                store.initialize_owner('duplicado', 'clave-ficticia-propietario')
        finally:
            store.close()
        scope = patch('core.ITERATIONS', 1000)
        scope.start()
        self.addCleanup(scope.stop)
        self.client = TestClient(self.make_app(),
                                 base_url='http://localhost')
        self.addCleanup(self.client.close)
        self.owner = self.login('propietario', 'clave-ficticia-propietario').json()['token']

    def make_app(self):
        self.factory = lambda: Store(self.path)
        return create_app(self.path, Path(self.tmp.name) / 'sessions.sqlite3', store_factory=self.factory)

    def login(self, name, password):
        return self.client.post('/v1/login', json={'name': name, 'password': password})

    def test_open_registration_requires_approval_and_preserves_pending_credentials(self):
        fields = dict(rut='12.345.678-5', first_name='Trabajadora', last_name='Ejemplo',
                      email='trabajadora@example.test', password='clave-ficticia-trabajadora')
        self.assertEqual(self.client.post('/v1/register', json=fields).status_code, 202)
        self.assertEqual(self.client.post('/v1/register', json={
            **fields, 'password': 'otra-clave-ficticia',
        }).status_code, 202)
        self.assertEqual(self.login(fields['rut'], fields['password']).status_code, 401)
        store = Store(self.path)
        try:
            store.actor = 'propietario'
            records = store.worker_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]['state'], 'pending')
            store.review_worker(records[0]['id'], 'approve', 'Jefe de Terreno')
        finally:
            store.close()
        self.assertEqual(self.login(fields['rut'], 'otra-clave-ficticia').status_code, 401)
        self.assertEqual(self.login(fields['rut'], fields['password']).status_code, 200)

    def test_private_initialization_binds_owner_identity(self):
        path = Path(self.tmp.name) / 'fresh-installation.sqlite3'
        store = Store(path)
        try:
            store.initialize_owner('propietario', 'clave-ficticia-propietario',
                                   rut_value='12.345.678-5', full_name='Propietario de prueba')
            store.login('123456785', 'clave-ficticia-propietario')
            self.assertEqual(store.role(), 'Administrador principal')
            self.assertEqual(len(store.accounts()), 1)
            self.assertEqual(store.worker_records(), [])
            with self.assertRaises(ValueError):
                store.authorize_worker('12345678-5')
        finally:
            store.close()

    def rpc(self, token, method, *args, write=False):
        headers = {'Authorization': 'Bearer ' + token}
        if write:
            revision = self.rpc(token, 'worker_records')
            self.assertEqual(revision.status_code, 200, revision.text)
            headers['If-Match'] = revision.headers['X-SEFEL-Revision']
        return self.client.post('/v1/call', headers=headers, json={'method': method, 'args': args})

    def submit(self, invitation, rut='12.345.678-5'):
        return self.client.post('/v1/register', json={
            'rut': rut, 'invitation': invitation, 'first_name': 'Persona',
            'last_name': 'De Prueba', 'email': 'persona@example.test',
            'password': 'clave-ficticia-trabajador',
        })

    def test_registration_and_durable_session_revocation(self):
        self.assertEqual(normalize_rut('12.345.678-5'), '12345678-5')
        self.assertEqual(normalize_rut('6-k'), '6-K')
        self.assertEqual(self.rpc(self.owner, 'role').json(), 'Administrador principal')
        self.assertEqual(self.rpc(self.owner, 'resources').status_code, 200)
        self.assertEqual(self.rpc(self.owner, 'block_account', 'propietario', write=True).status_code, 422)
        self.assertEqual(self.rpc(self.owner, 'create_account', 'directo', 'clave-ficticia-directa',
                                  'Cargo Mayor', write=True).status_code, 403)
        generic = self.submit('x' * 43)
        self.assertEqual(generic.status_code, 202)
        self.assertEqual(self.rpc(self.owner, 'worker_records').json(), [])
        self.assertEqual(self.submit('x' * 43, '12.345.678-9').status_code, 422)

        invitation = self.rpc(self.owner, 'authorize_worker', '123456785', write=True).json()['invitation']
        self.assertEqual(self.submit(invitation).json(), generic.json())
        self.assertEqual(self.submit(invitation).json(), generic.json())
        rows = self.rpc(self.owner, 'worker_records').json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['state'], 'pending')
        self.assertNotIn('password_digest', rows[0])
        worker_id = rows[0]['id']
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 401)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'approve',
                                  'Administrador principal', write=True).status_code, 422)
        result = self.rpc(self.owner, 'review_worker', worker_id, 'approve', 'Jefe de Terreno', write=True)
        self.assertEqual(result.status_code, 200, result.text)
        worker = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(worker, 'worker_records').status_code, 403)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'disable', write=True).status_code, 200)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'enable', write=True).status_code, 200)
        self.assertEqual(self.rpc(worker, 'role').status_code, 401)
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 200)

    def test_revoke_and_reject(self):
        invite = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        row = self.rpc(self.owner, 'worker_records').json()[0]
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'revoke', write=True).status_code, 200)
        self.assertEqual(self.submit(invite).status_code, 202)
        self.assertEqual(self.rpc(self.owner, 'worker_records').json()[0]['state'], 'revoked')
        replacement = self.rpc(self.owner, 'authorize_worker', '12.345.678-5', write=True).json()['invitation']
        self.submit(replacement)
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'reject', write=True).status_code, 200)
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 401)

    def test_parallel_submission_and_owner_recovery(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(lambda value: self.submit(invitation, value).status_code,
                                  ['12.345.678-5', '123456785']))
        self.assertEqual(codes, [202, 202])
        rows = self.rpc(self.owner, 'worker_records').json()
        self.assertEqual([(row['rut'], row['state']) for row in rows], [('12345678-5', 'pending')])
        self.assertEqual(len(self.rpc(self.owner, 'accounts').json()), 1)
        store = self.factory()
        try:
            store.recover_installation_owner('clave-ficticia-propietario-nueva')
        finally:
            store.close()
        self.assertEqual(self.rpc(self.owner, 'role').status_code, 401)
        self.assertEqual(self.login('propietario', 'clave-ficticia-propietario').status_code, 401)
        self.assertEqual(self.login('propietario', 'clave-ficticia-propietario-nueva').status_code, 200)

    def test_only_owner_assigns_technical_profile(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        self.submit(invitation)
        row = self.rpc(self.owner, 'worker_records').json()[0]
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'approve',
                                  'Administrador', write=True).status_code, 200)
        tech = self.login('12345678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(tech, 'resources').status_code, 403)
        self.assertEqual(self.rpc(tech, 'block_account', 'propietario', write=True).status_code, 422)
        second = self.rpc(tech, 'authorize_worker', '6-K', write=True).json()['invitation']
        self.submit(second, '6-k')
        target = self.rpc(tech, 'worker_records').json()[0]
        self.assertEqual(self.rpc(tech, 'review_worker', target['id'], 'approve',
                                  'Administrador', write=True).status_code, 422)
        self.assertEqual(self.rpc(tech, 'review_worker', target['id'], 'approve',
                                  'Jefe de Terreno', write=True).status_code, 200)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaWorkerTests(WorkerTests):
    def make_app(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        config['database'] = 'sefel_test_workers_' + secrets.token_hex(6)
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                               password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()
        root = Path(self.tmp.name)
        migrate(self.path, config, root / 'migration.json')
        self.factory = lambda: MariaStore(config, root / 'cache')
        return create_app(self.path, root / 'sessions.sqlite3', store_factory=self.factory)

if __name__ == '__main__':
    unittest.main()
