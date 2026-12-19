"""Create a new, fictitious SEFEL staging snapshot without connecting to a server."""
import argparse
import json
import random
import secrets
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from core import PROJECT_STATES, Store
from documents import build_pdf


LIMITS = {
    'resources': (1000, 10000), 'items': (500, 5000), 'budgets': (200, 2000),
    'contacts': (100, 1000), 'projects': (50, 500), 'users': (5, 51),
    'components_per_apu': (10, 20), 'lines_per_budget': (10, 20),
}


def decimal_string(cents):
    whole, fraction = divmod(cents, 100)
    return f'{whole}.{fraction:02}'


def populate(store, options, passwords):
    rng = random.Random(options.seed)
    store.create_admin('fixture_admin', passwords['fixture_admin'])
    with store.db:
        store.db.execute("UPDATE users SET role='Administrador' WHERE name='fixture_admin'")
    store.login('fixture_admin', passwords['fixture_admin'])
    for index in range(1, options.users):
        name = f'fixture_user_{index:02}'
        role = 'Cargo Mayor' if index == 1 or getattr(options, 'commercial_users', False) else 'Jefe de Terreno'
        store.create_account(name, passwords[name], role)
    with store.db:
        store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'fixture_user_01')")
    store.login('fixture_user_01', passwords['fixture_user_01'])
    contacts = [store.save_contact('Cliente', f'CLI-{i:06}', f'Cliente ficticio {i}')
                for i in range(1, options.contacts + 1)]
    resources = [store.save_resource(f'REC-{i:06}', f'Recurso ficticio {i}', 'Material', 'un',
                                     decimal_string(rng.randrange(1, 500000)))
                 for i in range(1, options.resources + 1)]
    items = []
    for i in range(1, options.items + 1):
        iid = store.save_item(f'PAR-{i:06}', f'Partida ficticia {i}', 'Fixture de carga', 'm²', create_apu=False)
        aid = store.save_apu(f'APU-{i:06}', f'APU ficticio {i}', 'm²')
        store.link_apu(iid, aid, '1')
        for rid in rng.sample(resources, options.components_per_apu):
            store.set_apu_component(aid, rid, decimal_string(rng.randrange(1, 1000)))
        items.append(iid)
    for i in range(1, options.budgets + 1):
        bid = store.save_budget(f'PRE-{i:06}', '2026-01-02', f'Obra ficticia {i}',
                                client_id=contacts[(i - 1) % len(contacts)])
        for iid in rng.sample(items, options.lines_per_budget):
            store.add_line(bid, iid, decimal_string(rng.randrange(1, 1000)))
        if i <= options.projects:
            store.issue(bid)
            store.document_bytes(bid, build_pdf(store.customer_document(bid)))
            store.mark_sent(bid)
            row = store.db.execute('SELECT id FROM projects WHERE budget_id=?', (bid,)).fetchone()
            store.advance_project(row['id'], PROJECT_STATES[1])
    return {**{key: getattr(options, key) for key in LIMITS}, 'seed': options.seed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='Directorio nuevo, privado, fuera del repositorio')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--commercial-users', action='store_true',
                        help='Usa Cargo Mayor para todas las cuentas ficticias excepto el administrador')
    parser.add_argument('--confirm-isolated-staging', action='store_true', required=True)
    for key, (default, _) in LIMITS.items():
        parser.add_argument('--' + key.replace('_', '-'), type=int, default=default)
    options = parser.parse_args()
    for key, (_, maximum) in LIMITS.items():
        lower = 2 if key == 'users' else (0 if key == 'projects' else 1)
        if not lower <= getattr(options, key) <= maximum:
            parser.error(f'{key} debe estar entre {lower} y {maximum}.')
    if not (options.projects <= options.budgets and options.lines_per_budget <= options.items
            and options.components_per_apu <= options.resources):
        parser.error('Revisar que los volúmenes de relaciones caben en los catálogos indicados.')
    destination = options.destination.resolve()
    repo = Path(__file__).resolve().parents[2]
    if destination == repo or repo in destination.parents or destination.exists():
        parser.error('Se requiere un directorio nuevo fuera del repositorio.')
    destination.mkdir()
    names = ['fixture_admin'] + [f'fixture_user_{i:02}' for i in range(1, options.users)]
    passwords = {name: secrets.token_urlsafe(30) for name in names}
    with (destination / 'accounts.private.json').open('x', encoding='utf-8') as stream:
        json.dump(passwords, stream, indent=2)
    with closing(Store(destination / 'fixture.sqlite3')) as store:
        manifest = populate(store, options, passwords)
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Fixture de staging generado. El manifiesto no contiene credenciales.')


if __name__ == '__main__':
    main()
