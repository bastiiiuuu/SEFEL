"""Offline, isolated import. Never reads or writes any FiveM table."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime,timezone
from itertools import chain
from pathlib import Path
from budget_sale_pricing import SALE_COLUMNS
from maria_store import Connection,schema_from_sqlite,protection_triggers
from core import Store
from expense_review_integrity import ExpenseReviewSnapshotError, validate_expense_reviews
from financial_idempotency import FinancialConfirmationError, validate_financial_confirmations
from snapshot_checksum import SnapshotChecksumError, verified_snapshot
from snapshot_commitment_validation import CommitmentSnapshotError, validate_commitment_records
from issued_snapshot_validation import IssuedSnapshotError, validate_issued_records
from project_log_integrity import ProjectLogSnapshotError, validate_project_log
from project_progress import validate_progress_snapshot
from supplier_price_integrity import SupplierPriceSnapshotError, validate_supplier_price_changes
from snapshot_attachment_validation import AttachmentSnapshotError, validate_attachment_records


class RestoreInProgress(ValueError):
    pass


class RestorePacketLimitError(ValueError):
    pass


@contextmanager
def locked_restore_destination(config):
    database = config['database'].casefold()
    lock_name = 'sefel:restore:' + hashlib.sha256(database.encode('utf-8')).hexdigest()[:48]
    with closing(Connection({**config, 'database': None})) as target:
        with closing(target.execute('SELECT GET_LOCK(?, 0) AS acquired', (lock_name,))) as cursor:
            if cursor.fetchone()['acquired'] != 1:
                raise RestoreInProgress('El destino ya tiene otra restauración o provisión en curso.')
        # MariaDB conserva el bloqueo durante los commits de DDL y lo libera al cerrar esta conexión.
        yield target


def validate_source_schema(source, *, legacy_projects=False):
    """Validate compatible source data and return DDL from the application schema."""
    with tempfile.TemporaryDirectory() as directory:
        reference=Store(Path(directory)/'schema.sqlite3')
        try:
            def shape(db):
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
                if any(not re.fullmatch('[a-z_]+',name) for name in tables):raise ValueError('Identificador no admitido.')
                return {name:{r[1]:(r[2],r[5]) for r in db.execute('PRAGMA table_info('+name+')')} for name in tables}
            expected_shape=shape(reference.db)
            source_shape = shape(source)
            budget_shape = source_shape.get('budgets', {})
            if 'budgets' in source_shape and not budget_shape.keys() & set(SALE_COLUMNS):
                for column in SALE_COLUMNS:
                    budget_shape[column] = expected_shape['budgets'][column]
            if legacy_projects:
                for name in ('project_name', 'project_client', 'project_client_id'):
                    expected_shape['projects'].pop(name)
                if 'project_budget_links' not in source_shape:
                    expected_shape.pop('project_budget_links')
            if 'project_log_entries' in source_shape:
                source_shape['project_log_entries'].setdefault(
                    'author_account', expected_shape['project_log_entries']['author_account'],
                )
            if source_shape != expected_shape:
                raise ValueError('La estructura de origen no coincide con SEFEL esquema 6.')
            for table in expected_shape:
                expected={(r[2],r[3],r[4]) for r in reference.db.execute('PRAGMA foreign_key_list('+table+')')}
                if legacy_projects and table == 'projects':
                    expected = {fk for fk in expected if fk[1] != 'project_client_id'}
                actual={(r[2],r[3],r[4]) for r in source.execute('PRAGMA foreign_key_list('+table+')')}
                if expected!=actual:raise ValueError('Las referencias del origen no coinciden con el esquema esperado.')
            return schema_from_sqlite(reference.db)
        finally:reference.close()


def fingerprint(rows):
    _, digest = _fingerprint_and_count(rows)
    return digest


def _fingerprint_and_count(rows):
    def normalize(value):
        if isinstance(value, bytes):
            return {'bytes_sha256': hashlib.sha256(value).hexdigest(), 'length': len(value)}
        return value

    serialized = sorted(json.dumps({key: normalize(value) for key, value in row.items()},
                                   sort_keys=True, ensure_ascii=False, separators=(',', ':')) for row in rows)
    digest = hashlib.sha256()
    for index, row in enumerate(serialized):
        if index:
            digest.update(b'\n')
        digest.update(row.encode('utf-8'))
    return len(serialized), digest.hexdigest()


def _insert_statement(table, columns):
    names = ','.join(f'`{column}`' for column in columns)
    parameters = ','.join('?' for _ in columns)
    return f'INSERT INTO `{table}` ({names}) VALUES ({parameters})'


def _check_pdf_packet_sizes(source, target):
    with closing(source.execute('SELECT budget_id,content,sha256,created_at FROM customer_documents')) as documents:
        first = documents.fetchone()
        if first is None:
            return
        limit = target.max_packet_bytes()
        query = _insert_statement('customer_documents', [column[0] for column in documents.description])
        for record in chain((first,), documents):
            if target.statement_packet_bytes(query, tuple(record)) > limit:
                raise RestorePacketLimitError(
                    'Un PDF válido supera max_allowed_packet del destino al codificar su inserción. '
                    'Comprueba el tamaño de paquete en el servidor autorizado y vuelve a intentar la restauración.'
                )


def _insert_source_rows(source, target, table):
    with closing(source.execute(f'SELECT * FROM {table}')) as rows:
        columns = [column[0] for column in rows.description]
        legacy_columns = ()
        if table == 'project_log_entries' and 'author_account' not in columns:
            legacy_columns = ('author_account',)
        if table == 'budgets' and not set(columns).intersection(SALE_COLUMNS):
            legacy_columns = SALE_COLUMNS
        columns.extend(legacy_columns)
        insert = _insert_statement(table, columns)
        for row in rows:
            values = tuple(row) + (None,) * len(legacy_columns)
            target.execute(insert, values).close()
            yield dict(zip(columns, values))


@contextmanager
def reserve_output(path):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            yield stream
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def validate_snapshot_domain(source):
    validate_issued_records(source)
    validate_supplier_price_changes(source)
    validate_project_log(source)
    validate_progress_snapshot(source)
    validate_expense_reviews(source)
    validate_financial_confirmations(source)
    validate_attachment_records(source)
    validate_commitment_records(source)


def backup_source(source, path):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    fd, name = tempfile.mkstemp(prefix=f'{path.stem}-antes-mariadb-{stamp}-', suffix='.sqlite3', dir=path.parent)
    os.close(fd)
    backup = Path(name)
    try:
        with closing(sqlite3.connect(backup)) as copy:
            source.backup(copy)
    except BaseException:
        backup.unlink(missing_ok=True)
        raise


def migrate(source_path,config,report_path):
    with reserve_output(report_path) as report_file:
        return import_snapshot(source_path, config, report_file)


def import_snapshot(source_path, config, report_file, *, target=None, create_destination=None):
    if not config['database'].startswith('sefel_'):raise ValueError('Solo se permite una base dedicada sefel_*.')
    source_path = Path(source_path)
    if not source_path.is_file():raise ValueError('No existe la base de origen.')
    with ExitStack() as resources:
        sqlite_path = resources.enter_context(verified_snapshot(source_path))
        source = resources.enter_context(closing(sqlite3.connect(sqlite_path.resolve().as_uri() + '?mode=ro', uri=True)))
        source.row_factory = sqlite3.Row
        source.execute('BEGIN')  # One consistent read snapshot for backup, copy and hashes.
        original_snapshot = source
        if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or source.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('El origen no supera la comprobación de integridad.')
        if source.execute('PRAGMA user_version').fetchone()[0]!=6:raise ValueError('Migra primero el origen al esquema 6 con SEFEL 1.8.0.')
        project_columns = {row[1] for row in source.execute('PRAGMA table_info(projects)')}
        if 'project_name' not in project_columns:
            # Nunca alterar el respaldo original. Validar primero su estructura y
            # copiar una instantánea coherente antes de aplicar migraciones SQLite.
            validate_source_schema(source, legacy_projects=True)
            validate_snapshot_domain(source)
            staged_dir = Path(resources.enter_context(tempfile.TemporaryDirectory()))
            staged_path = staged_dir / 'legacy.sqlite3'
            with closing(sqlite3.connect(staged_path)) as staged:
                source.backup(staged)
            with closing(Store(staged_path)):
                pass
            source = resources.enter_context(closing(sqlite3.connect(staged_path.resolve().as_uri() + '?mode=ro', uri=True)))
            source.row_factory = sqlite3.Row
            source.execute('BEGIN')
        table_definitions = validate_source_schema(source)
        validate_snapshot_domain(source)
        tables=[r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        # Topological insert order honours foreign keys. The supplier link is optional
        # but contacts must exist before resources, budgets and documents.
        order=['company','users','installation_owner','worker_enrollment','contacts','resources','items','apus','components','budgets','budget_lines','projects','project_assignments','customer_documents','audit','project_allocations','project_expenses','expense_receipts','expense_receipt_chunks','apu_catalog','apu_components','item_apus','issued_totals','project_commitments','expense_commitments','price_reference_history']
        order.extend(('project_log_entries', 'project_documents', 'project_document_chunks', 'budget_revisions'))
        order.extend(('supplier_price_offers', 'resource_price_changes'))
        order.extend(('quote_validity_settings', 'budget_quote_validity'))
        order.append('expense_reviews')
        order.append('financial_idempotency')
        order.append('project_progress_entries')
        order.append('project_budget_links')
        if set(order)!=set(tables):raise ValueError('Esquema de origen inesperado; se interrumpe la importación.')
        if target is None:
            target = resources.enter_context(locked_restore_destination(config))
        _check_pdf_packet_sizes(source, target)
        if create_destination is not None:
            backup_source(original_snapshot, source_path)
            create_destination()
        target.raw.select_db(config['database'])
        if target.execute('SHOW TABLES').fetchall():
            raise ValueError('La base de destino debe estar vacía. No se sobrescriben datos.')
        if create_destination is None:
            backup_source(original_snapshot, source_path)
        for statement in table_definitions:target.execute(statement)
        report={'captured_utc':datetime.now(timezone.utc).isoformat(),'target_database':config['database'],'schema':6,'tables':{}}
        with target:
            for table in order:
                count, expected_hash = _fingerprint_and_count(_insert_source_rows(source, target, table))
                with target.stream_rows(f'SELECT * FROM `{table}`') as rows:
                    columns = [column[0] for column in rows.description]
                    actual_count, actual_hash = _fingerprint_and_count(dict(zip(columns, row)) for row in rows)
                if count != actual_count or expected_hash != actual_hash:
                    raise ValueError('Diferencia en la migración de ' + table)
                report['tables'][table] = {'count': count, 'sha256': expected_hash, 'matched': True}
        for statement in protection_triggers():target.execute(statement)
        target.execute('CREATE TABLE sefel_metadata(schema_version BIGINT PRIMARY KEY)')
        target.execute('INSERT INTO sefel_metadata VALUES(6)')
        report['status']='IMPORTED_VERIFIED_NOT_CUTOVER'
        json.dump(report, report_file, indent=2)
        return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--config',type=Path,required=True);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding='utf-8-sig'))
        try:
            result = migrate(args.source, config, args.report)
        except (IssuedSnapshotError, AttachmentSnapshotError, ExpenseReviewSnapshotError, FinancialConfirmationError,
                ProjectLogSnapshotError, SupplierPriceSnapshotError) as error:
            raise SystemExit(str(error)) from None
        print('Importación verificada; tablas:',len(result['tables']),'. El origen y FiveM permanecen intactos.')
    except FileExistsError:
        raise SystemExit('El informe de migración ya existe. Selecciona una ruta nueva.') from None
    except (CommitmentSnapshotError, RestoreInProgress, RestorePacketLimitError, SnapshotChecksumError) as error:
        raise SystemExit(str(error)) from None
    except Exception:
        raise SystemExit('No se completó la migración. Conserva el origen y revisa el destino aislado; no publiques el servicio.') from None


if __name__=='__main__':main()
