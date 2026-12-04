"""Reconcile linked payments before importing an offline SQLite snapshot."""

from decimal import Decimal, InvalidOperation
from fractions import Fraction
from itertools import groupby


class CommitmentSnapshotError(ValueError):
    """An inconsistent commitment makes the snapshot unsafe to import."""


def _exact_money(value):
    number = Decimal(value)
    digits, exponent = number.as_tuple().digits, number.as_tuple().exponent
    if not number.is_finite() or number <= 0 or len(digits) > 100 or abs(exponent) > 100:
        raise ValueError('Importe fuera del rango de auditoría.')
    return Fraction(number)


def commitment_integrity_counts(source, *, has_reviews=False):
    """Count invalid links and balances using the same rules as recorded payments."""
    findings = {
        'payment_mismatch': source.execute('''SELECT COUNT(*) FROM expense_commitments l
            JOIN project_commitments c ON c.id=l.commitment_id
            JOIN project_expenses e ON e.id=l.expense_id
            WHERE e.project_id<>c.project_id OR e.category<>c.category''').fetchone()[0],
        'commitment_overpaid': 0,
        'commitment_balance_unverifiable': 0,
    }
    reviews = 'LEFT JOIN expense_reviews r ON r.expense_id=e.id' if has_reviews else ''
    approved = "AND (r.expense_id IS NULL OR r.status='aprobado')" if has_reviews else ''
    payments = source.execute(f'''SELECT c.id,c.amount,e.amount FROM expense_commitments l
        JOIN project_commitments c ON c.id=l.commitment_id
        JOIN project_expenses e ON e.id=l.expense_id
        {reviews}
        WHERE e.void_reason IS NULL {approved}
        ORDER BY c.id,e.id''')
    for _, group in groupby(payments, key=lambda row: row[0]):
        _, limit, first = next(group)
        try:
            paid = sum((_exact_money(row[2]) for row in group), _exact_money(first))
            if paid > _exact_money(limit):
                findings['commitment_overpaid'] += 1
        except (InvalidOperation, TypeError, ValueError):
            findings['commitment_balance_unverifiable'] += 1
    return findings


def validate_commitment_records(source):
    has_reviews = source.execute(
        "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='expense_reviews'"
    ).fetchone() is not None
    findings = commitment_integrity_counts(source, has_reviews=has_reviews)
    if findings['payment_mismatch']:
        raise CommitmentSnapshotError('El origen contiene un pago asociado a un compromiso de otro proyecto o categoría.')
    if findings['commitment_balance_unverifiable']:
        raise CommitmentSnapshotError('El origen contiene un compromiso con importes que no se pueden conciliar.')
    if findings['commitment_overpaid']:
        raise CommitmentSnapshotError('El origen contiene pagos que superan el importe de un compromiso.')
