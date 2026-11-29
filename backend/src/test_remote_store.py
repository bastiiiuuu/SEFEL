import ipaddress
import socket
import ssl
import tempfile
import threading
import time
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from urllib.request import build_opener,HTTPSHandler,HTTPHandler
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import uvicorn
from api_server import create_app
from core import Store
from remote_store import RemoteStore,NoRedirect


class RemoteHTTPSIntegration(unittest.TestCase):
    def test_verified_tls_two_clients_conflict_and_logout(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'business.sqlite3'
            store=Store(path)
            with patch('core.ITERATIONS',1000):store.create_admin('owner','test-password-2026')
            store.login('owner','test-password-2026');store.seed_demo();store.close()
            key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
            name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'SEFEL isolated TLS test')])
            now=datetime.now(timezone.utc)
            cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                  .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1))
                  .not_valid_after(now+timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
                  .add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True).sign(key,hashes.SHA256()))
            certpath=root/'cert.pem';keypath=root/'key.pem'
            certpath.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            keypath.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(20);port=sock.getsockname()[1]
            app=create_app(path,root/'sessions.sqlite3')
            server=uvicorn.Server(uvicorn.Config(app,ssl_certfile=str(certpath),ssl_keyfile=str(keypath),log_config=None,access_log=False))
            thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
            try:
                for _ in range(100):
                    if server.started:break
                    time.sleep(.02)
                self.assertTrue(server.started)
                url=f'https://127.0.0.1:{port}'
                untrusted=RemoteStore(url,root/'untrusted')
                with self.assertRaises(ValueError):untrusted.login('owner','test-password-2026')
                clients=[]
                for number in range(2):
                    client=RemoteStore(url,root/str(number))
                    client.opener=build_opener(HTTPSHandler(context=ssl.create_default_context(cafile=certpath)),HTTPHandler(),NoRedirect())
                    client.login('owner','test-password-2026');clients.append(client)
                first,second=clients;first.resources()
                second.save_resource('NET-TLS','Recurso HTTPS','Material','un','10')
                with self.assertRaises(ValueError):first.save_resource('STALE','Cambio desactualizado','Material','un','2')
                self.assertTrue(any(r['code']=='NET-TLS' for r in first.resources()))
                first.save_resource('FRESH','Cambio revisado','Material','un','3')
                destination=root/'download.sqlite3';first.backup(destination)
                self.assertTrue(destination.read_bytes().startswith(b'SQLite format 3\x00'))
                with self.assertRaises(ValueError):first.backup(first.path)
                first.logout()
                with self.assertRaises(PermissionError):first.resources()
                second.logout()
            finally:
                server.should_exit=True;thread.join(timeout=10);sock.close()
                self.assertFalse(thread.is_alive())

    def test_rejects_unsafe_endpoints(self):
        for url in ['http://example.com','https://user:password@example.com','https://example.com/?token=value','https:///missing-host']:
            with self.assertRaises(ValueError):RemoteStore(url,Path('unused'))


if __name__=='__main__':unittest.main()
