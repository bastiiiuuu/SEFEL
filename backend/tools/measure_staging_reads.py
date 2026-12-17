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


def timed_rpc(client, method, args, headers):
    start = time.perf_counter()
    response = client.post('/v1/call', json={'method': method, 'args': args}, headers=headers)
    return response, (method, response.status_code, len(response.content), (time.perf_counter() - start) * 1000)


def summarize(measurements, duration, *, engine, concurrency, sessions, workload):
    rows = []
    for method in dict.fromkeys(row[0] for row in measurements):
        subset = [row for row in measurements if row[0] == method]
        values = sorted(row[3] for row in subset)
        rows.append({
            'engine': engine, 'workload': workload, 'sessions': sessions, 'concurrency': concurrency,
            'method': method, 'requests': len(subset),
            'mean_ms': round(statistics.mean(values), 2), 'median_ms': round(statistics.median(values), 2),
            'p95_ms': round(values[math.ceil(len(values) * .95) - 1], 2),
            'p99_ms': round(values[math.ceil(len(values) * .99) - 1], 2),
            'max_ms': round(max(values), 2), 'non_200': sum(row[1] != 200 for row in subset),
            'conflicts_409': sum(row[1] == 409 for row in subset),
            'avg_response_bytes': int(statistics.mean(row[2] for row in subset)),
            'mix_rps': round(len(measurements) / duration, 2),
        })
    return rows


def measure(client, headers, repetitions, engine):
    def call(case):
        method, args = case
        return timed_rpc(client, method, args, headers)[1]

    result = []
    for threads in CONCURRENCY:
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=threads) as pool:
            measurements = list(pool.map(call, CASES * repetitions))
        result.extend(summarize(measurements, time.perf_counter() - start, engine=engine,
                                concurrency=threads, sessions=1, workload='reads'))
    return result


def commercial_sessions(client, passwords, count):
    sessions = []
    for index in range(1, count + 1):
        name = f'fixture_user_{index:02}'
        credentials = {'name': name, 'password': passwords[name]}
        login = client.post('/v1/login', json=credentials)
        if login.status_code == 429:
            retry = min(60, max(1, int(login.headers.get('Retry-After', '60'))))
            time.sleep(retry)
            login = client.post('/v1/login', json=credentials)
        login.raise_for_status()
        headers = {'Authorization': 'Bearer ' + login.json()['token']}
        role, _ = timed_rpc(client, 'role', [], headers)
        role.raise_for_status()
        if role.json() != 'Cargo Mayor':
            raise ValueError('Genera el fixture con --commercial-users para usar la carga mixta.')
        sessions.append(headers)
    return sessions


def measure_mixed(client, sessions, repetitions, engine):
    starting, _ = timed_rpc(client, 'budget_summaries', [], sessions[0])
    starting.raise_for_status()
    drafts = [row['id'] for row in starting.json() if row['status'] == 'En elaboración']
    if len(drafts) < len(sessions):
        raise ValueError('La carga mixta requiere un borrador sintético por cuenta comercial.')

    def execute(job):
        count, index, bid, headers = job
        measurements = []
        for iteration in range(repetitions):
            _, timing = timed_rpc(client, 'items', [], headers)
            measurements.append(timing)
            read, timing = timed_rpc(client, 'budget', [bid], headers)
            measurements.append(timing)
            if read.status_code != 200:
                continue
            revision = read.headers['X-SEFEL-Budget-Revision']
            budget = read.json()
            args = [budget['code'], budget['date'], f'Carga ficticia {count}-{index}-{iteration}',
                    budget['client'], bid, budget['client_id']]
            _, timing = timed_rpc(client, 'save_budget', args, {**headers, 'If-Match': revision})
            measurements.append(timing)
        return measurements

    result = []
    levels = sorted({n for n in CONCURRENCY if n <= len(sessions)} | {len(sessions)})
    for count in levels:
        jobs = ((count, index, bid, headers)
                for index, (bid, headers) in enumerate(zip(drafts[:count], sessions[:count], strict=True)))
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=count) as pool:
            measurements = [row for group in pool.map(execute, jobs) for row in group]
        result.extend(summarize(measurements, time.perf_counter() - start, engine=engine,
                                concurrency=count, sessions=count, workload='mixed'))
    return result


def main():
    parser = argparse.ArgumentParser(description='Medición de lecturas sobre un fixture sintético de staging.')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--maria-config', type=Path, help='JSON privado para un esquema local vacío sefel_test_*')
    parser.add_argument('--repetitions', type=int, default=8, help='Muestras por método y nivel de concurrencia')
    parser.add_argument('--mixed', action='store_true', help='Combina lecturas y edición de borradores sintéticos')
    parser.add_argument('--sessions', type=int, default=1, help='Cuentas comerciales distintas para la carga mixta')
    options = parser.parse_args()
    if not 1 <= options.repetitions <= 500:
        parser.error('--repetitions debe estar entre 1 y 500.')
    if not 1 <= options.sessions <= 50 or (options.sessions > 1 and not options.mixed):
        parser.error('--sessions admite 1 a 50 cuentas en carga mixta.')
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

    passwords = json.loads((fixture / 'accounts.private.json').read_text(encoding='utf-8'))
    if len(passwords) - 1 < options.sessions:
        parser.error('El fixture no tiene suficientes cuentas para el ensayo.')

    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        snapshot = staging / 'fixture.sqlite3'
        shutil.copyfile(fixture / 'fixture.sqlite3', snapshot)
        settings = {'trusted_hosts': ('testserver',)}
        if config is not None:
            migrate(snapshot, config, staging / 'migration.json')
            settings['store_factory'] = lambda: MariaStore(config, staging / 'cache.sqlite3')
        app = create_app(snapshot, staging / 'sessions.sqlite3', **settings)
        engine = 'mariadb' if config else 'sqlite'
        with TestClient(app) as client:
            sessions = commercial_sessions(client, passwords, options.sessions)
            if options.mixed:
                result = measure_mixed(client, sessions, options.repetitions, engine)
            else:
                result = measure(client, sessions[0], options.repetitions, engine)
    print(json.dumps(result, indent=2))
    return int(any(entry['non_200'] for entry in result))


if __name__ == '__main__':
    sys.exit(main())
