"""Isolated acceptance environment. Never connects outside loopback."""
import argparse
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import Store
from local_backend import config
from maria_store import MariaStore
from migrate_to_maria import migrate
from api_server import create_app


def seed(store, passwords):
    """Create fictitious users and an unissued academic acceptance budget."""
    store.create_admin('staging_admin', passwords['staging_admin'])
    with store.db:
        store.db.execute("UPDATE users SET role='Administrador' WHERE name='staging_admin'")
    store.login('staging_admin', passwords['staging_admin'])
    for name, role in [('staging_owner', 'Cargo Mayor'), ('staging_site', 'Jefe de Terreno')]:
        store.create_account(name, passwords[name], role)
    store.login('staging_owner', passwords['staging_owner'])
    store.automatic_creation_codes = True
    contact = store.save_contact('Cliente', None, 'Cliente ficticio de aceptación')
    item = store.save_item(None, 'Partida académica', 'Datos exclusivamente ficticios', 'm²')
    for name, category, unit, price, consumption in [
        ('Acero', 'Material', 'kg', '2000', '5'),
        ('Soldador', 'Mano de obra', 'h', '16000', '0.5'),
        ('Equipo', 'Equipo', 'h', '16000', '0.25'),
    ]:
        resource = store.save_resource(None, name, category, unit, price)
        store.set_component(item, resource, consumption)
    bid = store.save_budget(None, '2026-11-28', 'Obra ficticia de aceptación', client_id=contact)
    store.add_line(bid, item, '2.5')
    return {'budget_id': bid, 'item_id': item, 'expected_total': '55000.00'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['init', 'serve'])
    args = parser.parse_args()
    cfg = config()  # only 127.0.0.1 / sefel_dev_* or sefel_test_*
    runtime = Path(os.environ['SEFEL_STAGING_RUNTIME']).resolve()
    repo = Path(__file__).resolve().parents[2]
    if runtime == repo or repo in runtime.parents:
        raise ValueError('SEFEL_STAGING_RUNTIME debe estar fuera del repositorio y ser privado.')
    runtime.mkdir(parents=True, exist_ok=True)
    if args.command == 'init':
        passwords = {name: secrets.token_urlsafe(30) for name in
                     ('staging_admin', 'staging_owner', 'staging_site')}
        # Exclusive creation: a retry must never overwrite credentials of an existing environment.
        with (runtime / 'test-accounts.private.json').open('x', encoding='utf-8') as target:
            json.dump(passwords, target, indent=2)
        with tempfile.TemporaryDirectory(dir=runtime) as directory:
            source = Path(directory) / 'seed.sqlite3'
            store = Store(source)
            try:
                expected = seed(store, passwords)
            finally:
                store.close()
            migrate(source, cfg, runtime / 'migration-report.json')
        (runtime / 'acceptance-data.json').write_text(json.dumps(expected, indent=2), encoding='utf-8')
        print('Staging inicializado. Cuentas privadas guardadas fuera del repositorio; DEMO deshabilitado.')
    else:
        checked = MariaStore(cfg, runtime / 'cache')
        checked.close()
        import uvicorn
        app = create_app(runtime / 'cache', runtime / 'sessions.sqlite3',
                         store_factory=lambda: MariaStore(cfg, runtime / 'cache'),
                         development=False, automatic_codes=True)
        uvicorn.run(app, host='127.0.0.1', port=int(os.environ.get('SEFEL_API_PORT', '8766')),
                    proxy_headers=False, access_log=False, limit_concurrency=20)


if __name__ == '__main__':
    main()
