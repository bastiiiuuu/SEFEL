import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from admin_totp import enroll, totp
from api_server import create_app, state_connection
from core import Store


class AdministrativeFactorTests(unittest.TestCase):
    def test_rfc_vector(self):
        self.assertEqual(totp(b'12345678901234567890', 1), '287082')

    def test_session_enforcement_and_single_use_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, state = root / 'database.sqlite3', root / 'sessions.sqlite3'
            store = Store(data)
            try:
                store.initialize_owner('propietario', 'clave-ficticia-propietario')
            finally:
                store.close()
            credentials = {'name': 'propietario', 'password': 'clave-ficticia-propietario'}
            now = 20000 * 30
            cipher = Fernet(Fernet.generate_key())
            with TestClient(create_app(data, state, clock=lambda: now),
                            base_url='http://localhost') as legacy:
                session = legacy.post('/v1/login', json=credentials).json()['token']
            app = create_app(data, state, clock=lambda: now, totp_cipher=cipher)
            with TestClient(app, base_url='http://localhost') as client:
                old_headers = {'Authorization': 'Bearer ' + session}
                self.assertEqual(client.post('/v1/call', headers=old_headers,
                                             json={'method': 'role'}).status_code, 401)
                self.assertEqual(client.post('/v1/login', json=credentials).status_code, 401)
                secret = b'12345678901234567890'
                with state_connection(state) as db:
                    codes = enroll(db, cipher, 'propietario', secret, 19999)
                for code in (totp(secret, 20000), codes[0]):
                    supplied = {**credentials, 'second_factor': code}
                    response = client.post('/v1/login', json=supplied)
                    self.assertEqual(response.status_code, 200)
                    headers = {'Authorization': 'Bearer ' + response.json()['token']}
                    self.assertEqual(client.post('/v1/call', headers=headers,
                                                 json={'method': 'role'}).status_code, 200)
                    self.assertEqual(client.post('/v1/login', json=supplied).status_code, 401)
                self.assertEqual(client.post('/v1/login', json={**credentials, 'second_factor': '000000'}).status_code, 401)
                self.assertEqual(client.post('/v1/login', json={**credentials, 'second_factor': codes[1]}).status_code, 429)
                # Tras expirar la ventana de 60s, el código de recuperación no usado funciona una sola vez
                now += 61
                ok = client.post('/v1/login', json={**credentials, 'second_factor': codes[1]})
                self.assertEqual(ok.status_code, 200)
                self.assertEqual(client.post('/v1/login', json={**credentials, 'second_factor': codes[1]}).status_code, 401)
