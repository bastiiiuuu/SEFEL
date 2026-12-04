"""Preflight validation of the issued records in an offline SQLite snapshot."""
import hashlib
from decimal import Decimal, InvalidOperation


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
