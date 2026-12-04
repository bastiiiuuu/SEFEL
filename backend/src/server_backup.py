"""Scheduled server backup with integrity check; existing files are never overwritten."""
import argparse
import hashlib
import json
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
from maria_store import MariaStore


def backup(config,destination):
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path=destination/('SEFEL-'+stamp+'.sqlite3')
    store=MariaStore(config,destination/'cache')
    try:
        store._export_snapshot(path)
        with store.db:store.event('respaldo programado',account='servicio-respaldo')
    finally:store.close()
    db=sqlite3.connect(path)
    try:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('El respaldo no supera integridad; no se declara válido.')
    finally:db.close()
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    path.with_suffix('.sha256').write_text(digest,encoding='ascii')
    return path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--config',type=Path,required=True);parser.add_argument('--destination',type=Path,required=True)
    args=parser.parse_args();backup(json.loads(args.config.read_text(encoding='utf-8-sig')),args.destination)
    print('Respaldo creado y verificado. Copiar además a un destino fuera del VPS.')


if __name__=='__main__':main()
