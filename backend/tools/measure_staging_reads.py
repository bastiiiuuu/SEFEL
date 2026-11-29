import argparse
import json
import shutil
import math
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

parser = argparse.ArgumentParser(description='Medición local de lecturas sobre una copia del fixture SQLite de staging.')
parser.add_argument('fixture', type=Path)
fixture = parser.parse_args().fixture.resolve(strict=True)
manifest = json.loads((fixture / 'manifest.json').read_text())
if 'seed' not in manifest or 'resources' not in manifest:
    parser.error('Selecciona un fixture completo generado para staging.')
passwords = json.loads((fixture / 'accounts.private.json').read_text())
samples = [
    ('role', []), ('resources', ['Recurso ficticio 1']), ('items', []),
    ('apu_breakdown', [1]), ('apu_template_cost', [1]), ('budget', [1]),
    ('budget_summaries', []), ('active_project_financials', []),
]
with tempfile.TemporaryDirectory() as directory:
    snapshot = Path(directory) / 'fixture.sqlite3'
    shutil.copyfile(fixture / 'fixture.sqlite3', snapshot)
    app = create_app(snapshot, Path(directory) / 'sessions.sqlite3', trusted_hosts=('testserver',))
    with TestClient(app) as client:
        login = client.post('/v1/login', json={'name': 'fixture_user_01', 'password': passwords['fixture_user_01']})
        login.raise_for_status()
        headers = {'Authorization': 'Bearer ' + login.json()['token']}
        result = []
        def call(case):
            method, args = case
            start = time.perf_counter()
            response = client.post('/v1/call', json={'method': method, 'args': args}, headers=headers)
            return method, response.status_code, len(response.content), (time.perf_counter() - start) * 1000
        for threads in (1, 5, 10, 20, 50):
            start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=threads) as pool:
                measurements = list(pool.map(call, samples * 8))
            duration = time.perf_counter() - start
            for method, _ in samples:
                subset = [row for row in measurements if row[0] == method]
                values = sorted(row[3] for row in subset)
                percentile = lambda p: values[math.ceil(len(values) * p) - 1]
                result.append({'concurrency': threads, 'method': method, 'requests': len(subset),
                               'mean_ms': round(statistics.mean(values), 2),
                               'median_ms': round(statistics.median(values), 2),
                               'p95_ms': round(percentile(.95), 2), 'p99_ms': round(percentile(.99), 2),
                               'max_ms': round(max(values), 2), 'non_200': sum(row[1] != 200 for row in subset),
                               'avg_response_bytes': int(statistics.mean(row[2] for row in subset)),
                               'mix_rps': round(len(measurements) / duration, 2)})
        print(json.dumps(result, indent=2))
