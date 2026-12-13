"""Prepare an independently verified, pre-progress SQLite snapshot for isolated restore."""
import argparse
import hashlib
import os
import re
import sqlite3
import tempfile
from contextlib import ExitStack, closing
from pathlib import Path


def prepare(source, destination, expected_sha256):
    from core import Store
    from issued_snapshot_validation import validate_issued_records
    from supplier_price_integrity import validate_supplier_price_changes
    from project_log_integrity import validate_project_log
    from expense_review_integrity import validate_expense_reviews
    from financial_idempotency import validate_financial_confirmations
    from snapshot_attachment_validation import validate_attachment_records
    from snapshot_commitment_validation import validate_commitment_records
    from migrate_to_maria import validate_source_schema
    from project_progress import validate_progress_snapshot

    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', expected_sha256):
        raise ValueError('Indica la huella SHA-256 verificada independientemente.')
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or not source.is_file():
        raise ValueError('El origen debe ser un archivo regular, no un enlace.')
    if destination.suffix.casefold() != '.sqlite3':
        raise ValueError('El destino debe ser un archivo SQLite nuevo.')
    marker = destination.with_suffix('.sha256')
    with ExitStack() as incomplete:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        incomplete.callback(destination.unlink, missing_ok=True)
        target = incomplete.enter_context(os.fdopen(fd, 'wb'))
        marker_fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        incomplete.callback(marker.unlink, missing_ok=True)
        marker_file = incomplete.enter_context(os.fdopen(marker_fd, 'w', encoding='ascii'))
        wal = Path(str(source) + '-wal')
        if wal.exists() and wal.stat().st_size:
            raise ValueError('El origen tiene un archivo WAL activo; usa un respaldo autocontenido.')
        digest = hashlib.sha256()
        with source.open('rb') as original:
            while block := original.read(1024 * 1024):
                digest.update(block)
                target.write(block)
        target.close()
        if digest.hexdigest() != expected_sha256.lower():
            raise ValueError('El origen no coincide con la huella esperada.')
        if wal.exists() and wal.stat().st_size:
            raise ValueError('El origen tiene un archivo WAL activo; usa un respaldo autocontenido.')
        with tempfile.TemporaryDirectory(prefix='sefel-progress-schema-') as directory:
            reference = Store(Path(directory) / 'reference.sqlite3')
            try:
                definitions = reference.db.execute(
                    "SELECT sql FROM sqlite_master WHERE tbl_name='project_progress_entries' "
                    "AND sql IS NOT NULL ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END"
                ).fetchall()
                with closing(sqlite3.connect(destination)) as db, db:
                    db.row_factory = sqlite3.Row
                    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone():
                        raise ValueError('El origen no supera la comprobación de integridad.')
                    if db.execute('PRAGMA user_version').fetchone()[0] != 6:
                        raise ValueError('Solo se admite una copia de esquema 6.')
                    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_progress_entries'").fetchone():
                        raise ValueError('La copia ya contiene la tabla de avance físico.')
                    for definition in definitions:
                        db.execute(definition[0])
                    validate_source_schema(db)
                    validate_issued_records(db)
                    validate_supplier_price_changes(db)
                    validate_project_log(db)
                    validate_progress_snapshot(db)
                    validate_expense_reviews(db)
                    validate_financial_confirmations(db)
                    validate_attachment_records(db)
                    validate_commitment_records(db)
            finally:
                reference.close()
        with destination.open('rb') as stream:
            output_sha256 = hashlib.file_digest(stream, 'sha256').hexdigest()
        marker_file.write(output_sha256)
        marker_file.flush()
        marker_file.close()
        incomplete.pop_all()
    return output_sha256


def main():
    parser = argparse.ArgumentParser(description='Preparar una copia antigua verificada sin modificar el origen.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--expected-sha256', required=True)
    args = parser.parse_args()
    digest = prepare(args.source, args.destination, args.expected_sha256)
    print('Copia preparada; SHA-256:', digest)


if __name__ == '__main__':
    main()
