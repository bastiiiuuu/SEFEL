"""Enroll a privileged account from a private server console."""

import argparse
import base64
import getpass
import json
import secrets
import sys
import time
from pathlib import Path

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from admin_totp import ADMIN_ROLES, SCHEMA, enroll, totp
from api_server import state_connection
from maria_store import MariaStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maria-config', required=True, type=Path)
    parser.add_argument('--state', required=True, type=Path)
    parser.add_argument('--key', required=True, type=Path)
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty() or not args.state.is_file():
        parser.error('Usa la consola privada del servidor y la ruta de sesiones existente.')
    config = json.loads(args.maria_config.read_text(encoding='utf-8-sig'))
    if config['host'] not in ('localhost', '127.0.0.1'):
        parser.error('Ejecuta el procedimiento junto a la instancia MariaDB.')

    cipher = Fernet(args.key.read_bytes().strip())
    store = MariaStore(config, args.state.parent / 'cache')
    try:
        store.login(input('Usuario o RUT: '), getpass.getpass('Contraseña actual: '))
        if store.role() not in ADMIN_ROLES:
            parser.error('Se requiere un perfil administrativo.')
        secret = secrets.token_bytes(20)
        print('Agrega esta clave a tu aplicación autenticadora (30 segundos, 6 dígitos):')
        print(base64.b32encode(secret).decode('ascii'))
        code = getpass.getpass('Código de confirmación: ')
        step = int(time.time()) // 30
        accepted = next((value for value in (step, step - 1)
                         if secrets.compare_digest(totp(secret, value), code)), None)
        if accepted is None:
            parser.error('Código incorrecto. Se conservó la configuración anterior.')
        with state_connection(args.state) as db:
            db.executescript(SCHEMA)
            codes = enroll(db, cipher, store.actor, secret, accepted)
        print('Conserva estos códigos de recuperación de un solo uso en un lugar privado:')
        print('\n'.join(codes))
    finally:
        store.close()


if __name__ == '__main__':
    main()
