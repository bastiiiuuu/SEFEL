import argparse
import json
import os
import sqlite3
import shutil
import tempfile
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from academic_features import TABLES
from core import Store
from maria_store import MariaStore, schema_from_sqlite, protection_triggers
from migrate_to_maria import fingerprint, reserve_output


@contextmanager
def _upgrade_report(path, database):
    path = Path(path)
    with ExitStack() as reports:
        try:
            stream = reports.enter_context(reserve_output(path))
        except FileExistsError:
            if path.is_symlink() or not path.is_file():
                raise ValueError('La ruta del informe está ocupada por otro archivo.') from None
            try:
                previous = json.loads(path.read_text(encoding='utf-8-sig'))
            except (OSError, ValueError):
                raise ValueError('La ruta del informe está ocupada por otro archivo.') from None
            if (not isinstance(previous, dict) or previous.get('status') != 'UPGRADED_VERIFIED'
                    or previous.get('schema') != 6 or previous.get('target_database') != database):
                raise ValueError('La ruta del informe está ocupada por otro archivo.') from None
            stream = tempfile.NamedTemporaryFile(
                mode='w', encoding='utf-8', dir=path.parent, prefix=f'.{path.name}-', delete=False,
            )
            temporary = Path(stream.name)
            try:
                with stream:
                    yield stream
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
        else:
            yield stream


def upgrade(config, backup_directory, report_path):
    if config.get('host', '127.0.0.1') not in ('127.0.0.1', 'localhost'):
        raise ValueError('Ejecuta la actualización dentro del servidor.')
    destination = Path(backup_directory)
    destination.mkdir(parents=True, exist_ok=True)
    with closing(MariaStore(config, destination / 'cache', allow_legacy_export=True)) as store:
        version = store.db.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version']
        if version == 6:
            return {'status': 'ALREADY_CURRENT', 'schema': 6}
        if version != 5:
            raise ValueError('La actualización requiere esquema 5.')
        with _upgrade_report(report_path, config['database']) as stream:
            report = _upgrade_schema(store, config['database'], destination)
            json.dump(report, stream, indent=2)
        with store.db:
            store.db.execute('UPDATE sefel_metadata SET schema_version=6 WHERE schema_version=5')
        return report


def _upgrade_schema(store, database, destination):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
    snapshot = destination / ('sefel-before-1.8-' + stamp + '.sqlite3')
    store._export_snapshot(snapshot)
    existing = [next(iter(row.values())) for row in store.db.execute('SHOW TABLES').fetchall()]
    original = {name: fingerprint(store.db.execute('SELECT * FROM `'+name+'`').fetchall())
                for name in existing if name not in TABLES and name != 'sefel_metadata'}
    migrated_path=destination / ('sefel-migrated-1.8-' + stamp + '.sqlite3')
    shutil.copy2(snapshot,migrated_path)
    migrated = Store(migrated_path)
    migrated.close()
    db = sqlite3.connect(migrated_path)
    db.row_factory = sqlite3.Row
    try:
        for statement in schema_from_sqlite(db):
            if any(statement.startswith('CREATE TABLE `'+name+'`') or statement.startswith('ALTER TABLE `'+name+'`') for name in TABLES):
                if statement.startswith('CREATE TABLE'):
                    statement = statement.replace('CREATE TABLE', 'CREATE TABLE IF NOT EXISTS', 1)
                    store.db.execute(statement)
                else:
                    # Fresh CREATE statements already preserve unique keys; FKs
                    # are added only on a clean first attempt, before import.
                    table = statement.split('`')[1]
                    source_column = statement.split('`')[3]
                    found = store.db.execute('SELECT 1 FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? AND COLUMN_NAME=? AND REFERENCED_TABLE_NAME IS NOT NULL', (table,source_column)).fetchone()
                    if not found:
                        store.db.execute(statement)
        with store.db:
            store.db.execute('BEGIN IMMEDIATE')
            for table in TABLES:
                rows = [dict(row) for row in db.execute('SELECT * FROM '+table)]
                for row in rows:
                    columns = list(row)
                    existing_row = store.db.execute('SELECT * FROM '+table+' WHERE '+ ' AND '.join(name+'=?' for name in columns), list(row.values())).fetchone()
                    if existing_row:
                        continue
                    store.db.execute('INSERT INTO '+table+' ('+','.join(columns)+') VALUES ('+','.join('?' for _ in columns)+')', list(row.values()))
                if fingerprint(rows) != fingerprint(store.db.execute('SELECT * FROM '+table).fetchall()):
                    raise ValueError('La migración no coincide: '+table)
            for table, digest in original.items():
                if fingerprint(store.db.execute('SELECT * FROM `'+table+'`').fetchall()) != digest:
                    raise ValueError('Cambió una tabla histórica: '+table)
        for statement in protection_triggers():
            if 'protect_frozen_' in statement:
                name=statement.split()[2]
                found=store.db.execute('SELECT 1 FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=DATABASE() AND TRIGGER_NAME=?',(name,)).fetchone()
                if not found:store.db.execute(statement)
        report = {'status': 'UPGRADED_VERIFIED', 'schema': 6, 'backup': str(snapshot),
                  'original_tables_unchanged': sorted(original), 'new_tables': list(TABLES),
                  'original_hashes': original, 'target_database': database,
                  'new_hashes': {name: fingerprint(store.db.execute('SELECT * FROM `'+name+'`').fetchall())
                                 for name in TABLES},
                  'verified_utc': datetime.now(timezone.utc).isoformat()}
        return report
    finally:
        db.close()


def rollback(config, report_path):
    report = json.loads(Path(report_path).read_text(encoding='utf-8'))
    hashes = report.get('original_hashes', {})
    new_hashes = report.get('new_hashes', {})
    original_tables = report.get('original_tables_unchanged', [])
    if (report.get('status') != 'UPGRADED_VERIFIED' or report.get('target_database') != config['database']
            or not isinstance(hashes, dict) or not hashes
            or not isinstance(original_tables, list) or sorted(hashes) != sorted(original_tables)
            or not isinstance(new_hashes, dict) or set(new_hashes) != set(TABLES)
            or hashes.keys() & new_hashes.keys()):
        raise ValueError('Informe de recuperación incompleto o correspondiente a otra base.')
    store = MariaStore(config, Path(report_path).parent / 'cache', allow_legacy_export=True)
    try:
        with store.db.execute('SHOW TABLES') as cursor:
            current_tables = {next(iter(row.values())) for row in cursor.fetchall()}
        if current_tables != {'sefel_metadata', *hashes, *new_hashes}:
            raise ValueError('El inventario actual no coincide con el informe de recuperación.')
        for table, digest in {**hashes, **new_hashes}.items():
            if not table.replace('_', '').isalpha():
                raise ValueError('Informe de recuperación inválido.')
            if fingerprint(store.db.execute('SELECT * FROM '+table).fetchall()) != digest:
                raise ValueError('Hay cambios posteriores; se requiere recuperación revisada para conservarlos.')
        with store.db:
            store.db.execute('UPDATE sefel_metadata SET schema_version=5 WHERE schema_version=6')
        return {'status': 'ROLLED_BACK_WITHOUT_BUSINESS_CHANGES'}
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--backups', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--rollback-report', type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf-8-sig'))
    if args.rollback_report:
        result = rollback(config, args.rollback_report)
    else:
        if not args.backups or not args.report:
            parser.error('--backups y --report son obligatorios para actualizar.')
        result = upgrade(config, args.backups, args.report)
    print(result['status'])
