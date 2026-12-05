"""Check a SQLite backup copy without opening a service or modifying the file."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from itertools import groupby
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

DDL_GROUPS = {
    'expense_receipts': {'expense_receipts', 'expense_receipt_chunks'},
    'project_documents': {'project_documents', 'project_document_chunks'},
    'budget_revisions': {'budget_revisions'},
    'supplier_pricing': {'supplier_price_offers', 'resource_price_changes'},
    'quote_validity': {'quote_validity_settings', 'budget_quote_validity'},
    'expense_reviews': {'expense_reviews'},
    'financial_idempotency': {'financial_idempotency'},
}


def _installed_groups(db, errors):
    present = {table for (table,) in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    installed = set()
    for group, tables in DDL_GROUPS.items():
        found = tables & present
        if found == tables:
            installed.add(group)
        elif found:
            errors[f'{group}.missing_table'] = len(tables - found)
    return installed


def _exact_money(value):
    number = Decimal(value)
    # Bound the exact fraction used by the auditor, including damaged exports.
    if (not number.is_finite() or number <= 0 or len(number.as_tuple().digits) > 100
            or abs(number.as_tuple().exponent) > 100):
        raise ValueError('Importe fuera del rango de auditoría.')
    return Fraction(number)


def _check_commitments(db, has_reviews, errors):
    joins = ''
    included = ''
    if has_reviews:
        joins = 'LEFT JOIN expense_reviews r ON r.expense_id=e.id'
        included = "AND (r.expense_id IS NULL OR r.status='aprobado')"
    rows = db.execute(f'''SELECT c.id,c.amount,e.amount FROM expense_commitments l
        JOIN project_commitments c ON c.id=l.commitment_id
        JOIN project_expenses e ON e.id=l.expense_id {joins}
        WHERE e.void_reason IS NULL AND e.project_id=c.project_id AND e.category=c.category {included}
        ORDER BY c.id''')
    for _, payments in groupby(rows, key=lambda row: row[0]):
        _, commitment, first_payment = next(payments)
        try:
            total = _exact_money(first_payment) + sum(_exact_money(payment[2]) for payment in payments)
            errors['commitment_overpaid'] += total > _exact_money(commitment)
        except (InvalidOperation, TypeError, ValueError):
            errors['commitment_balance_unverifiable'] += 1


def _attachment_errors(db, table, chunks, chunk_key):
    failures = 0
    for identifier, size, expected in db.execute(f'SELECT id,size_bytes,sha256 FROM {table}'):
        if type(size) is not int or not 1 <= size <= 10_000_000:
            failures += 1
            continue
        pieces = db.execute(
            f'SELECT part_number,CASE WHEN length(content) BETWEEN 1 AND 262144 THEN content END '
            f'FROM {chunks} WHERE {chunk_key}=? ORDER BY part_number', (identifier,),
        )
        digest = hashlib.sha256()
        length = 0
        for position, (part, data) in enumerate(pieces):
            if part != position or not isinstance(data, bytes):
                failures += 1
                break
            length += len(data)
            if length > size:
                failures += 1
                break
            digest.update(data)
        else:
            failures += length != size or digest.hexdigest() != expected
    return failures


def _check_optional_domains(db, groups, errors, observations):
    if 'expense_receipts' in groups:
        errors['expense_receipt_invalid'] = _attachment_errors(db, 'expense_receipts', 'expense_receipt_chunks', 'receipt_id')
    if 'project_documents' in groups:
        errors['project_document_invalid'] = _attachment_errors(db, 'project_documents', 'project_document_chunks', 'document_id')
    if 'expense_reviews' in groups:
        errors['expense_review_same_author'] = db.execute('''SELECT COUNT(*) FROM expense_reviews r
            JOIN project_expenses e ON e.id=r.expense_id WHERE r.reviewed_by=e.account''').fetchone()[0]
        observations['expenses_awaiting_review'] = db.execute('''SELECT COUNT(*) FROM expense_reviews r
            JOIN project_expenses e ON e.id=r.expense_id WHERE r.status='pendiente' AND e.void_reason IS NULL''').fetchone()[0]
    if 'budget_revisions' in groups:
        errors['budget_revision_lineage'] = db.execute('''SELECT COUNT(*) FROM budget_revisions r
            JOIN budgets b ON b.id=r.parent_id LEFT JOIN budget_revisions parent ON parent.budget_id=r.parent_id
            WHERE b.status<>'Emitido' OR r.root_id<>COALESCE(parent.root_id,r.parent_id)''').fetchone()[0]
        errors['multiple_projects_in_budget_family'] = db.execute('''SELECT COUNT(*) FROM (
            SELECT COALESCE(r.root_id,p.budget_id) AS root FROM projects p
            LEFT JOIN budget_revisions r ON r.budget_id=p.budget_id GROUP BY root HAVING COUNT(*)>1)''').fetchone()[0]
    if 'supplier_pricing' in groups:
        errors['supplier_price_change_mismatch'] = db.execute('''SELECT COUNT(*) FROM resource_price_changes c
            JOIN supplier_price_offers o ON o.id=c.offer_id
            WHERE o.resource_id<>c.resource_id OR c.supplier_id IS NOT o.supplier_id''').fetchone()[0]
    if 'quote_validity' in groups:
        for start, end, days, status in db.execute('''SELECT v.valid_from,v.valid_until,v.days,b.status
            FROM budget_quote_validity v JOIN budgets b ON b.id=v.budget_id'''):
            try:
                start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
                duration = (end_date - start_date).days + 1
                if start_date.isoformat() != start or end_date.isoformat() != end:
                    duration = None
            except (ValueError, TypeError):
                duration = None
            errors['quote_validity_mismatch'] += duration != days or status != 'Emitido'
    if 'financial_idempotency' in groups:
        errors['financial_confirmation_mismatch'] = db.execute('''SELECT COUNT(*) FROM financial_idempotency f
            LEFT JOIN project_expenses e ON f.operation='add_expense' AND e.id=f.result_id
            LEFT JOIN project_commitments c ON f.operation='add_commitment' AND c.id=f.result_id
            WHERE COALESCE(e.project_id,c.project_id) IS NOT f.project_id
               OR COALESCE(e.account,c.account) IS NOT f.account''').fetchone()[0]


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
        groups = _installed_groups(db, errors)
        _check_commitments(db, 'expense_reviews' in groups, errors)
        _check_optional_domains(db, groups, errors, findings)
        return {'schema_version': version, 'errors': {k: v for k, v in errors.items() if v},
                'observations': findings, 'checked_optional_groups': sorted(groups)}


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
