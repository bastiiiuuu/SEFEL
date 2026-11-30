"""Create the initial owner and provision an empty, dedicated MariaDB database."""
import argparse
import getpass
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from core import Store
from provision_maria import provision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maria-admin-config', required=True, type=Path)
    parser.add_argument('--database', required=True)
    parser.add_argument('--runtime-config', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    for path in (args.maria_admin_config, args.runtime_config, args.report):
        if repo in path.resolve().parents:
            parser.error('Usa un directorio privado fuera del repositorio.')
    if not sys.stdin.isatty():
        parser.error('Ejecuta la inicialización en una terminal interactiva.')
    if args.runtime_config.exists() or args.report.exists():
        parser.error('Selecciona archivos de salida nuevos.')
    username = input('Usuario propietario: ')
    full_name = input('Nombre completo del propietario: ')
    rut = input('RUT del propietario: ')
    password = getpass.getpass('Contraseña nueva: ')
    if password != getpass.getpass('Confirma la contraseña: '):
        parser.error('Las contraseñas no coinciden.')
    config = json.loads(args.maria_admin_config.read_text(encoding='utf-8-sig'))
    with tempfile.TemporaryDirectory(prefix='sefel-owner-') as folder:
        db = Path(folder) / 'new.sqlite3'
        store = Store(db)
        try:
            store.initialize_owner(username, password, rut_value=rut, full_name=full_name)
        finally:
            store.close()
        provision(db, config, args.database, args.runtime_config, args.report)
    print('Instalación inicializada con una cuenta propietaria.')


if __name__ == '__main__':
    main()
