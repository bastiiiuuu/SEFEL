"""Run the packaged server against a synthetic temporary SQLite database."""
import argparse
import json
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import closing
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pypdf import PdfReader
from core import Store
from wire import decode


def request(url, body=None, token=None, revision=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if revision:
        headers['If-Match'] = revision
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=headers)
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.loads(response.read()), response.headers


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('executable', type=Path)
    args = parser.parse_args()
    if not args.executable.is_file():
        raise SystemExit('No se encontró el servidor de prueba.')
    with tempfile.TemporaryDirectory(prefix='sefel-smoke-') as temporary:
        root = Path(temporary)
        password = secrets.token_urlsafe(24)
        with closing(Store(root / 'synthetic.sqlite3')) as store:
            store.create_admin('smoke_owner', password)
            store.login('smoke_owner', password)
            store.seed_demo()
            bid = store.save_budget('TEST-1', '2026-12-18', 'Obra de prueba', 'Cliente de prueba')
            store.add_line(bid, store.items()[0]['id'], '1')
            for component in json.loads(store.lines(bid)[0]['breakdown']):
                store.set_budget_component_tax(bid, component['id'], 'creditable_included' if component['category'] == 'Material' else 'full_cost')
            store.set_budget_sale_pricing(bid, '119000.00', '5000.00')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        server = subprocess.Popen([str(args.executable), 'serve', '--data', str(root / 'synthetic.sqlite3'),
                                   '--state', str(root / 'sessions.sqlite3'), '--port', str(port),
                                   '--public-host', '127.0.0.1'], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            base = f'http://127.0.0.1:{port}'
            for _ in range(80):
                if server.poll() is not None:
                    raise RuntimeError(f'El servidor terminó al iniciar ({server.returncode}).')
                try:
                    request(base + '/health')
                    break
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(0.25)
            else:
                raise RuntimeError('El servidor no respondió en el plazo de prueba.')
            login, _ = request(base + '/v1/login', {'name': 'smoke_owner', 'password': password})
            token = login['token']
            capabilities, _ = request(base + '/v1/call', {'method': 'client_capabilities'}, token)
            if 'quote-validity-explicit-v1' not in capabilities:
                raise RuntimeError('El servidor empaquetado no contiene la versión esperada.')
            if 'sodimac-public-catalog-v2' not in capabilities:
                raise RuntimeError('El servidor empaquetado no contiene el índice de productos.')
            catalog, _ = request(base + '/v1/sodimac/catalog-v2?q=cemento', token=token)
            if catalog['total'] != 0 or catalog['products']:
                raise RuntimeError('El índice de prueba no partió vacío.')
            _, headers = request(base + '/v1/call', {'method': 'budget', 'args': [bid]}, token)
            revision = headers['X-SEFEL-Budget-Revision']
            request(base + '/v1/call', {'method': 'issue_classified_with_validity', 'args': [bid, '2026-12-18', 7]}, token, revision)
            encoded, _ = request(base + '/v1/call', {'method': 'document_bytes', 'args': [bid]}, token)
            pdf = decode(encoded)
            text = ''.join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
            for expected in ('COTIZACIÓN VÁLIDA POR 7 DÍAS', 'sefel.ltda@gmail.com', '119.000,00', '19.000,00'):
                if expected not in text:
                    raise RuntimeError('El PDF empaquetado no contiene los datos esperados.')
            print('Servidor empaquetado: inicio, autenticación, índice, emisión, IVA, vigencia y PDF verificados con datos ficticios.')
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()
