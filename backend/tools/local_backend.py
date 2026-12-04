import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from core import Store
from maria_store import MariaStore
from migrate_to_maria import migrate
from api_server import create_app


def config():
    name = os.environ['SEFEL_DB_NAME']
    host = os.environ.get('SEFEL_DB_HOST', '127.0.0.1')
    if host != '127.0.0.1' or not re.fullmatch(r'sefel_(dev|test)_[a-z0-9_]+', name):
        raise ValueError('Solo loopback y bases sefel_dev_* o sefel_test_*.')
    return dict(host=host, port=int(os.environ.get('SEFEL_DB_PORT', '3307')),
                database=name, user=os.environ['SEFEL_DB_USER'], password=os.environ['SEFEL_DB_PASSWORD'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['init', 'serve'])
    args = parser.parse_args()
    cfg = config()
    runtime = ROOT/'runtime'
    runtime.mkdir(exist_ok=True)
    if args.command == 'init':
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/'seed.sqlite3'
            store = Store(source)
            try:
                store.create_admin(os.environ['SEFEL_ADMIN_NAME'], os.environ['SEFEL_ADMIN_PASSWORD'])
                with store.db:
                    store.db.execute("UPDATE users SET role='Administrador'")
            finally:
                store.close()
            migrate(source, cfg, runtime/f"migration-report-{cfg['database']}.json")
        print('Esquema local y cuenta creados; no se cargaron datos DEMO.')
    else:
        checked = MariaStore(cfg, runtime/'cache')
        checked.close()
        import uvicorn
        app = create_app(runtime/'cache', runtime/'sessions.sqlite3',
                         store_factory=lambda: MariaStore(cfg, runtime/'cache'),
                         development=True, automatic_codes=True)
        uvicorn.run(app, host='127.0.0.1', port=int(os.environ.get('SEFEL_API_PORT', '8766')),
                    proxy_headers=False, access_log=False, limit_concurrency=20)


if __name__ == '__main__':
    main()
