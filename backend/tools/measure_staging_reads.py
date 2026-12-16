import argparse
import json
import math
import re
import shutil
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src'))

from api_server import create_app
from fastapi.testclient import TestClient
from maria_store import MariaStore
from migrate_to_maria import migrate


CASES = [
    ('role', []), ('resources', ['Recurso ficticio 1']), ('items', []),
    ('apu_breakdown', [1]), ('apu_template_cost', [1]), ('budget', [1]),
    ('budget_summaries', []), ('active_project_financials', []),
]
CONCURRENCY = (1, 5, 10, 20, 50)


def maria_configuration(path):
    config = json.loads(path.read_text(encoding='utf-8-sig'))
    if (not isinstance(config, dict) or config.get('host') != '127.0.0.1'
            or not isinstance(config.get('database'), str)
            or not re.fullmatch(r'sefel_test_[a-z0-9_]+', config['database'])
            or type(config.get('port')) is not int or not 1 <= config['port'] <= 65535
            or not all(isinstance(config.get(field), str) for field in ('user', 'password'))
            or not config['user']):
        raise ValueError('Se requiere una configuración de MariaDB local para un esquema descartable sefel_test_*.')
    return {field: config[field] for field in ('host', 'port', 'user', 'password', 'database')}


def measure(client, headers, repetitions, engine):
    def call(case):
        method, args = case
        start = time.perf_counter()
        response = client.post('/v1/call', json={'method': method, 'args': args}, headers=headers)
        return method, response.status_code, len(response.content), (time.perf_counter() - start) * 1000

    result = []
    for threads in CONCURRENCY:
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=threads) as pool:
            measurements = list(pool.map(call, CASES * repetitions))
        duration = time.perf_counter() - start
        for method, _ in CASES:
            subset = [row for row in measurements if row[0] == method]
            values = sorted(row[3] for row in subset)
            result.append({
                'engine': engine, 'concurrency': threads, 'method': method, 'requests': len(subset),
                'mean_ms': round(statistics.mean(values), 2), 'median_ms': round(statistics.median(values), 2),
                'p95_ms': round(values[math.ceil(len(values) * .95) - 1], 2),
                'p99_ms': round(values[math.ceil(len(values) * .99) - 1], 2),
                'max_ms': round(max(values), 2), 'non_200': sum(row[1] != 200 for row in subset),
                'avg_response_bytes': int(statistics.mean(row[2] for row in subset)),
                'mix_rps': round(len(measurements) / duration, 2),
            })
    return result


def main():
    parser = argparse.ArgumentParser(description='Medición de lecturas sobre un fixture sintético de staging.')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--maria-config', type=Path, help='JSON privado para un esquema local vacío sefel_test_*')
    parser.add_argument('--repetitions', type=int, default=8, help='Muestras por método y nivel de concurrencia')
    options = parser.parse_args()
    if not 1 <= options.repetitions <= 500:
        parser.error('--repetitions debe estar entre 1 y 500.')
    fixture = options.fixture.resolve(strict=True)
    manifest = json.loads((fixture / 'manifest.json').read_text(encoding='utf-8'))
    if 'seed' not in manifest or 'resources' not in manifest:
        parser.error('Selecciona un fixture completo generado para staging.')
    config = None
    if options.maria_config:
        try:
            config = maria_configuration(options.maria_config)
        except (OSError, ValueError) as error:
            parser.error(str(error))

    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        snapshot = staging / 'fixture.sqlite3'
        shutil.copyfile(fixture / 'fixture.sqlite3', snapshot)
        settings = {'trusted_hosts': ('testserver',)}
        if config is not None:
            migrate(snapshot, config, staging / 'migration.json')
            settings['store_factory'] = lambda: MariaStore(config, staging / 'cache.sqlite3')
        app = create_app(snapshot, staging / 'sessions.sqlite3', **settings)
        passwords = json.loads((fixture / 'accounts.private.json').read_text(encoding='utf-8'))
        with TestClient(app) as client:
            login = client.post('/v1/login', json={'name': 'fixture_user_01',
                                                  'password': passwords['fixture_user_01']})
            login.raise_for_status()
            headers = {'Authorization': 'Bearer ' + login.json()['token']}
            result = measure(client, headers, options.repetitions, 'mariadb' if config else 'sqlite')
    print(json.dumps(result, indent=2))
    return int(any(entry['non_200'] for entry in result))


if __name__ == '__main__':
    sys.exit(main())
