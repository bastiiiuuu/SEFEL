"""Offline, isolated import. Never reads or writes any FiveM table."""
import argparse
import hashlib
import json
import re
import sqlite3
import tempfile
from datetime import datetime,timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from maria_store import Connection,schema_from_sqlite,protection_triggers
from core import Store


def validate_source_schema(source):
    """Reject unexpected identifiers/types before constructing any target DDL."""
    with tempfile.TemporaryDirectory() as directory:
        reference=Store(Path(directory)/'schema.sqlite3')
        try:
            def shape(db):
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
                if any(not re.fullmatch('[a-z_]+',name) for name in tables):raise ValueError('Identificador no admitido.')
                return {name:{r[1]:(r[2],r[5]) for r in db.execute('PRAGMA table_info('+name+')')} for name in tables}
            expected_shape=shape(reference.db)
            if shape(source)!=expected_shape:raise ValueError('La estructura de origen no coincide con SEFEL esquema 6.')
            for table in expected_shape:
                expected={(r[2],r[3],r[4]) for r in reference.db.execute('PRAGMA foreign_key_list('+table+')')}
                actual={(r[2],r[3],r[4]) for r in source.execute('PRAGMA foreign_key_list('+table+')')}
                if expected!=actual:raise ValueError('Las referencias del origen no coinciden con el esquema esperado.')
        finally:reference.close()


def fingerprint(rows):
    def normalize(value):
        if isinstance(value,bytes):return {'bytes_sha256':hashlib.sha256(value).hexdigest(),'length':len(value)}
        return value
    normalized=[{k:normalize(v) for k,v in row.items()} for row in rows]
    serial=sorted(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')) for r in normalized)
    return hashlib.sha256('\n'.join(serial).encode()).hexdigest()


class IssuedSnapshotError(ValueError):
    """An issued record makes an otherwise readable snapshot unsafe to import."""


def validate_issued_records(source):
    # Issued amounts must remain frozen, even if the copy preserves every byte.
    for subtotal, in source.execute('''SELECT t.subtotal FROM budgets b
        LEFT JOIN budget_lines l ON l.budget_id=b.id
        LEFT JOIN issued_totals t ON t.line_id=l.id
        WHERE b.status='Emitido' '''):
        if subtotal is None:
            raise IssuedSnapshotError('El origen contiene un presupuesto emitido sin partidas o subtotales congelados.')
        error = 'El origen contiene un subtotal congelado inválido.'
        try:
            amount = Decimal(subtotal)
        except (InvalidOperation, TypeError):
            raise IssuedSnapshotError(error) from None
        if not amount.is_finite() or amount < 0:
            raise IssuedSnapshotError(error)

    for content, expected in source.execute('SELECT content,sha256 FROM customer_documents'):
        if (not isinstance(content, bytes) or not content.startswith(b'%PDF-')
                or hashlib.sha256(content).hexdigest() != expected):
            raise IssuedSnapshotError('El origen contiene un PDF con huella inválida.')


def migrate(source_path,config,report_path):
    if not config['database'].startswith('sefel_'):raise ValueError('Solo se permite una base dedicada sefel_*.')
    if not Path(source_path).is_file():raise ValueError('No existe la base de origen.')
    source=sqlite3.connect('file:'+Path(source_path).resolve().as_posix()+'?mode=ro',uri=True)
    source.row_factory=sqlite3.Row
    target=Connection(config)
    try:
        source.execute('BEGIN')  # One consistent read snapshot for backup, copy and hashes.
        if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or source.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('El origen no supera la comprobación de integridad.')
        if source.execute('PRAGMA user_version').fetchone()[0]!=6:raise ValueError('Migra primero el origen al esquema 6 con SEFEL 1.8.0.')
        validate_source_schema(source)
        validate_issued_records(source)
        if target.execute('SHOW TABLES').fetchall():raise ValueError('La base de destino debe estar vacía. No se sobrescriben datos.')
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        backup=Path(source_path).with_name(Path(source_path).stem+'-antes-mariadb-'+stamp+'.sqlite3')
        copy=sqlite3.connect(backup)
        try:source.backup(copy)
        finally:copy.close()
        for statement in schema_from_sqlite(source):target.execute(statement)
        tables=[r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        # Topological insert order honours foreign keys. The supplier link is optional
        # but contacts must exist before resources, budgets and documents.
        order=['company','users','installation_owner','worker_enrollment','contacts','resources','items','apus','components','budgets','budget_lines','projects','project_assignments','customer_documents','audit','project_allocations','project_expenses','apu_catalog','apu_components','item_apus','issued_totals','project_commitments','expense_commitments','price_reference_history']
        if set(order)!=set(tables):raise ValueError('Esquema de origen inesperado; se interrumpe la importación.')
        report={'captured_utc':datetime.now(timezone.utc).isoformat(),'target_database':config['database'],'schema':6,'tables':{}}
        with target:
            for table in order:
                rows=[dict(r) for r in source.execute('SELECT * FROM '+table)]
                for row in rows:
                    names=list(row)
                    target.execute('INSERT INTO `'+table+'` ('+','.join('`'+n+'`' for n in names)+') VALUES ('+','.join('?' for _ in names)+')',list(row.values()))
                actual=target.execute('SELECT * FROM `'+table+'`').fetchall()
                expected_hash=fingerprint(rows);actual_hash=fingerprint(actual)
                if len(rows)!=len(actual) or expected_hash!=actual_hash:raise ValueError('Diferencia en la migración de '+table)
                report['tables'][table]={'count':len(rows),'sha256':expected_hash,'matched':True}
        for statement in protection_triggers():target.execute(statement)
        target.execute('CREATE TABLE sefel_metadata(schema_version BIGINT PRIMARY KEY)')
        target.execute('INSERT INTO sefel_metadata VALUES(6)')
        report['status']='IMPORTED_VERIFIED_NOT_CUTOVER'
        Path(report_path).write_text(json.dumps(report,indent=2),encoding='utf-8')
        return report
    finally:source.close();target.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--config',type=Path,required=True);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    try:
        result=migrate(args.source,json.loads(args.config.read_text(encoding='utf-8-sig')),args.report)
        print('Importación verificada; tablas:',len(result['tables']),'. El origen y FiveM permanecen intactos.')
    except Exception as error:
        if isinstance(error, IssuedSnapshotError):
            raise SystemExit(str(error)) from None
        raise SystemExit('No se completó la migración. Conserva el origen y revisa el destino aislado; no publiques el servicio.') from None


if __name__=='__main__':main()
