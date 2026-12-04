"""Preflight validation of the issued records in an offline SQLite snapshot."""
import hashlib
from decimal import Decimal, InvalidOperation


class IssuedSnapshotError(ValueError):
    """An issued record makes an otherwise readable snapshot unsafe to import."""


def budget_revision_integrity_counts(source):
    """Count invalid revision links and families with more than one project."""
    invalid_lineage = source.execute('''SELECT COUNT(*) FROM budget_revisions r
        JOIN budgets b ON b.id=r.parent_id
        LEFT JOIN budget_revisions parent ON parent.budget_id=r.parent_id
        WHERE b.status<>'Emitido' OR r.root_id<>COALESCE(parent.root_id,r.parent_id)''').fetchone()[0]
    duplicate_families = source.execute('''SELECT COUNT(*) FROM (
        SELECT COALESCE(r.root_id,p.budget_id) AS root
        FROM projects p LEFT JOIN budget_revisions r ON r.budget_id=p.budget_id
        GROUP BY root HAVING COUNT(*)>1)''').fetchone()[0]
    return {'budget_revision_lineage': invalid_lineage, 'multiple_projects_in_budget_family': duplicate_families}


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

    families = budget_revision_integrity_counts(source)
    if families['budget_revision_lineage']:
        raise IssuedSnapshotError('El origen contiene una revisión con linaje inválido.')
    if families['multiple_projects_in_budget_family']:
        raise IssuedSnapshotError('El origen contiene más de un proyecto en la misma familia de presupuestos.')
