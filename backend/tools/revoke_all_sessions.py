"""Revoke API sessions in the existing state file during a stopped-service recovery."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def revoke_sessions(state_path):
    uri = Path(state_path).resolve().as_uri() + '?mode=rw'
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        columns = {row[1] for row in db.execute('PRAGMA table_info(sessions)')}
        if not {'sessions', 'ip_attempts'} <= tables or not {'digest', 'account', 'expires'} <= columns:
            raise ValueError('El archivo no tiene el esquema de estado de la API SEFEL.')
        # The session table has no dependent objects in the API schema.
        if db.execute("SELECT 1 FROM sqlite_schema WHERE type='trigger' AND tbl_name='sessions'").fetchone():
            raise ValueError('El archivo de sesiones tiene una estructura inesperada.')
        return db.execute('DELETE FROM sessions').rowcount


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True, help='Archivo --state de la API detenida.')
    args = parser.parse_args()
    try:
        revoked = revoke_sessions(args.state)
    except (OSError, ValueError, sqlite3.Error):
        print('No se revocaron las sesiones. Verifica el archivo de estado y que el servicio esté detenido.',
              file=sys.stderr)
        return 1
    print(json.dumps({'revoked_sessions': revoked}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
