"""Restore the existing owner account through the authorized local console."""
import argparse
import getpass
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from maria_store import MariaStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maria-config', required=True, type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if not sys.stdin.isatty() or repo in args.maria_config.resolve().parents:
        parser.error('Usa una consola interactiva y una configuración fuera del repositorio.')
    config = json.loads(args.maria_config.read_text(encoding='utf-8-sig'))
    if config.get('host', '127.0.0.1') not in ('localhost', '127.0.0.1'):
        parser.error('Ejecuta la recuperación junto a la instancia MariaDB.')
    password = getpass.getpass('Contraseña nueva del propietario: ')
    if password != getpass.getpass('Confirma la contraseña: '):
        parser.error('Las contraseñas no coinciden.')
    store = MariaStore(config, args.maria_config.parent / 'cache')
    try:
        store.recover_installation_owner(password)
    finally:
        store.close()
    print('Contraseña sustituida y sesiones previas invalidadas.')


if __name__ == '__main__':
    main()
