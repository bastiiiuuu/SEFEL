"""Scheduled server backup with integrity check; existing files are never overwritten."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import ExitStack, closing
from datetime import datetime,timezone
from pathlib import Path
from maria_store import MariaStore
from migrate_to_maria import validate_snapshot_domain


def backup(config, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = destination / f'SEFEL-{stamp}.sqlite3'
    marker = path.with_suffix('.sha256')
    cache = destination / 'cache'

    with ExitStack() as incomplete:
        with closing(MariaStore(config, cache)) as store:
            store._export_snapshot(path)
            incomplete.callback(path.unlink, missing_ok=True)
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            db.execute('BEGIN')
            if (db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok'
                    or db.execute('PRAGMA foreign_key_check').fetchone()):
                raise ValueError('El respaldo no supera integridad; no se declara válido.')
            validate_snapshot_domain(db)
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        with marker.open('x', encoding='ascii') as stream:
            incomplete.callback(marker.unlink, missing_ok=True)
            stream.write(digest)
        incomplete.pop_all()

    # Preserve a verified copy if the audit database is temporarily unavailable.
    with closing(MariaStore(config, cache)) as store, store.db:
        store.event('respaldo programado', account='servicio-respaldo')
    return path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--config',type=Path,required=True);parser.add_argument('--destination',type=Path,required=True)
    args=parser.parse_args();backup(json.loads(args.config.read_text(encoding='utf-8-sig')),args.destination)
    print('Respaldo creado y verificado. Copiar además a un destino fuera del VPS.')


if __name__=='__main__':main()
