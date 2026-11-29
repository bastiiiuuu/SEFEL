"""Check a SQLite backup copy without opening a service or modifying the file."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path


ERROR_COUNTS = {
    'empty_issued_budget': "SELECT COUNT(*) FROM budgets b WHERE b.status='Emitido' AND NOT EXISTS (SELECT 1 FROM budget_lines l WHERE l.budget_id=b.id)",
    'missing_frozen_subtotal': "SELECT COUNT(*) FROM budget_lines l JOIN budgets b ON b.id=l.budget_id LEFT JOIN issued_totals t ON t.line_id=l.id WHERE b.status='Emitido' AND t.line_id IS NULL",
    'payment_mismatch': """SELECT COUNT(*) FROM expense_commitments x
        JOIN project_expenses e ON e.id=x.expense_id JOIN project_commitments c ON c.id=x.commitment_id
        WHERE e.project_id<>c.project_id OR e.category<>c.category""",
}

OBSERVATION_COUNTS = {
    'draft_without_lines': "SELECT COUNT(*) FROM budgets b WHERE b.status='En elaboración' AND NOT EXISTS (SELECT 1 FROM budget_lines l WHERE l.budget_id=b.id)",
    'issued_pdf_absent': "SELECT COUNT(*) FROM budgets b WHERE b.status='Emitido' AND NOT EXISTS (SELECT 1 FROM customer_documents d WHERE d.budget_id=b.id)",
    'active_item_without_active_apu': """SELECT COUNT(*) FROM items i WHERE i.active=1 AND NOT EXISTS
        (SELECT 1 FROM item_apus l JOIN apu_catalog a ON a.id=l.apu_id WHERE l.item_id=i.id AND a.active=1)""",
    'active_apu_with_inactive_resource': """SELECT COUNT(DISTINCT a.id) FROM apu_catalog a
        JOIN apu_components c ON c.apu_id=a.id JOIN resources r ON r.id=c.resource_id
        WHERE a.active=1 AND r.active=0""",
    'void_expense': "SELECT COUNT(*) FROM project_expenses WHERE void_reason IS NOT NULL",
    'similar_active_commitments': """SELECT COUNT(*) FROM (SELECT project_id,category,description,amount
        FROM project_commitments WHERE closed_reason IS NULL
        GROUP BY project_id,category,description,amount HAVING COUNT(*)>1) matches""",
}

DECIMALS = {
    'resources': {'price': False}, 'apu_components': {'consumption': True},
    'item_apus': {'factor': True}, 'budget_lines': {'quantity': True, 'unit_price': False},
    'issued_totals': {'subtotal': False}, 'project_allocations': {'amount': False},
    'project_expenses': {'amount': True}, 'project_commitments': {'amount': True},
}


def audit(path):
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError('Selecciona un archivo de respaldo SQLite.')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version != 6:
            raise ValueError('El diagnóstico requiere un respaldo lógico SEFEL de esquema 6.')
        errors = Counter()
        findings = {name: db.execute(sql).fetchone()[0] for name, sql in OBSERVATION_COUNTS.items()}
        errors['sqlite_integrity'] = sum(row != ('ok',) for row in db.execute('PRAGMA integrity_check'))
        errors['foreign_key'] = sum(1 for _ in db.execute('PRAGMA foreign_key_check'))
        for name, sql in ERROR_COUNTS.items():
            errors[name] = db.execute(sql).fetchone()[0]
        for table in ('resources', 'items', 'apu_catalog', 'budgets', 'contacts'):
            kind = 'kind,' if table == 'contacts' else ''
            query = f'SELECT COUNT(*) FROM (SELECT {kind}upper(code) FROM {table} GROUP BY {kind}upper(code) HAVING COUNT(*)>1)'
            errors[f'{table}.duplicate_code'] = db.execute(query).fetchone()[0]
        for table, fields in DECIMALS.items():
            for field, positive in fields.items():
                name = f'{table}.{field}'
                for (value,) in db.execute(f'SELECT {field} FROM {table}'):
                    try:
                        parsed = Decimal(value)
                        if not parsed.is_finite() or parsed < 0 or (positive and parsed == 0):
                            errors[name] += 1
                    except (InvalidOperation, TypeError, ValueError):
                        errors[name] += 1
        for content, expected in db.execute('SELECT content,sha256 FROM customer_documents'):
            if not isinstance(content, bytes) or not content.startswith(b'%PDF-') or hashlib.sha256(content).hexdigest() != expected:
                errors['pdf_invalid'] += 1
        return {'schema_version': version, 'errors': {k: v for k, v in errors.items() if v}, 'observations': findings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.snapshot)
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(2, 'No se pudo examinar el respaldo lógico SEFEL de esquema 6.\n')
    print(json.dumps(result, indent=2))
    return int(bool(result['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
