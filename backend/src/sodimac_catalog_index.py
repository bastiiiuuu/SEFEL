"""Resumable reference index, separate from the commercial database.

The listing is dynamic; even visiting every reported page is an estimate,
not a guarantee that every product was seen. No SEFEL resource is modified.
"""
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.robotparser import RobotFileParser

from sodimac_catalog_parse import parse_catalog, parse_pagination
from sodimac_catalog_refresh import CATEGORIES, HOST, MAX_PAGE_BYTES, USER_AGENT, fetch

MAX_PAGES = 9_999


def _connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=10)
    db.execute('PRAGMA busy_timeout=10000')
    db.execute('CREATE TABLE IF NOT EXISTS products (url TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL, observed_at TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS progress (category TEXT PRIMARY KEY, next_page INTEGER NOT NULL, total_pages INTEGER NOT NULL, limited INTEGER NOT NULL DEFAULT 0)')
    db.commit()
    return db


def start_new_cycle(path):
    """Start over without removing observations from the previous cycle."""
    db = _connect(path)
    try:
        with db:
            db.execute('UPDATE progress SET next_page=1,total_pages=0,limited=0')
    finally:
        db.close()


def update_batch(path, categories=tuple(CATEGORIES), fetcher=fetch, max_requests=18, pause=time.sleep, stop=None):
    """Commit each page and its cursor together; a failed page is retryable.

    Called by a single background worker. A source failure is propagated; the
    last successful page and all earlier cached products remain available.
    """
    if not categories or len(set(categories)) != len(categories) or any(c not in CATEGORIES for c in categories):
        raise ValueError('Selecciona categorías disponibles.')
    if not 1 <= max_requests <= 100:
        raise ValueError('Límite de páginas inválido.')
    robots = RobotFileParser()
    robots.parse(fetcher(HOST + '/robots.txt', 1_000_000).splitlines())
    db = _connect(path)
    try:
        with db:
            db.executemany('INSERT OR IGNORE INTO progress(category,next_page,total_pages) VALUES (?,1,0)', ((c,) for c in categories))
        requests = 0
        while requests < max_requests and not (stop and stop.is_set()):
            changed = False
            for category in categories:
                if requests >= max_requests or (stop and stop.is_set()):
                    break
                next_page, total = db.execute('SELECT next_page,total_pages FROM progress WHERE category=?', (category,)).fetchone()
                if total and next_page > total:
                    continue
                base = CATEGORIES[category]
                url = base if next_page == 1 else f'{base}?page={next_page}'
                if not robots.can_fetch(USER_AGENT, url):
                    raise PermissionError('La fuente no autoriza esta página.')
                content = fetcher(url, MAX_PAGE_BYTES)
                pause(1.0)
                info, rows = parse_pagination(content), parse_catalog(content)
                if not info or info['page'] != next_page or not rows:
                    raise ValueError('La fuente no devolvió una página verificable; se conserva el avance.')
                observed = datetime.now(timezone.utc).isoformat(timespec='seconds')
                pages = min(info['pages'], MAX_PAGES)
                # Count may change during traversal. Never move backwards or
                # claim absolute coverage when the source itself is dynamic.
                with db:
                    db.executemany('INSERT INTO products(url,name,payload,observed_at) VALUES (?,?,?,?) ON CONFLICT(url) DO UPDATE SET name=excluded.name,payload=excluded.payload,observed_at=excluded.observed_at',
                                   ((row['url'], row['name'], json.dumps(row, ensure_ascii=False), observed) for row in rows))
                    db.execute('UPDATE progress SET next_page=?,total_pages=?,limited=? WHERE category=?',
                               (next_page + 1, pages, int(info['pages'] > MAX_PAGES), category))
                requests += 1
                changed = True
            if not changed:
                break
        progress = [{'category': c, 'next_page': n, 'total_pages': t, 'limited': bool(limited)}
                    for c, n, t, limited in db.execute('SELECT category,next_page,total_pages,limited FROM progress ORDER BY category') if c in categories]
        return {'requests': requests, 'finished': all(p['total_pages'] and p['next_page'] > p['total_pages'] for p in progress), 'progress': progress}
    finally:
        db.close()


def search(path, query='', offset=0, limit=50):
    """Read a bounded page from the local index with per-product observation time."""
    if not isinstance(query, str) or len(query) > 100 or not 0 <= offset <= 1_000_000 or not 1 <= limit <= 100:
        raise ValueError('Búsqueda inválida.')
    db = _connect(path)
    try:
        escaped = query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        pattern = '%' + escaped + '%'
        where = "name LIKE ? ESCAPE '\\' OR json_extract(payload,'$.sku_id') LIKE ? ESCAPE '\\'"
        total = db.execute('SELECT count(*) FROM products WHERE ' + where, (pattern, pattern)).fetchone()[0]
        rows = db.execute('SELECT payload,observed_at FROM products WHERE ' + where + ' ORDER BY name,url LIMIT ? OFFSET ?', (pattern, pattern, limit, offset)).fetchall()
        progress = [{'category': c, 'next_page': n, 'total_pages': t, 'limited': bool(limited)}
                    for c, n, t, limited in db.execute('SELECT category,next_page,total_pages,limited FROM progress ORDER BY category')]
        return {'total': total, 'products': [{**json.loads(payload), 'observed_at': observed} for payload, observed in rows], 'progress': progress}
    finally:
        db.close()
