"""Preflight validation of the issued records in an offline SQLite snapshot."""
from contextlib import closing
from decimal import Decimal, InvalidOperation

from customer_pdf_integrity import DRAFT_PROJECTS, archived_pdf_rows, matches_customer_pdf_hash
from quote_validity import validated_days, validity_dates


class IssuedSnapshotError(ValueError):
    """An issued record makes an otherwise readable snapshot unsafe to import."""


def budget_revision_integrity_counts(source):
    """Count invalid revision links and families with more than one project."""
    invalid_lineage = source.execute('''SELECT COUNT(*) FROM budget_revisions r
        JOIN budgets b ON b.id=r.parent_id
        LEFT JOIN budget_revisions parent ON parent.budget_id=r.parent_id
        WHERE b.status<>'Emitido' OR r.root_id<>COALESCE(parent.root_id,r.parent_id)''').fetchone()[0]
    has_links = source.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_budget_links'").fetchone()
    associations = '''SELECT p.id AS project_id, p.budget_id AS budget_id
                      FROM projects p WHERE p.budget_id IS NOT NULL'''
    if has_links:
        associations += ' UNION ALL SELECT project_id, budget_id FROM project_budget_links'
    duplicate_families = source.execute('''SELECT COUNT(*) FROM (
        SELECT COALESCE(r.root_id,a.budget_id) AS root
        FROM (''' + associations + ''') a LEFT JOIN budget_revisions r ON r.budget_id=a.budget_id
        GROUP BY root HAVING COUNT(DISTINCT a.project_id)>1)''').fetchone()[0]
    return {'budget_revision_lineage': invalid_lineage, 'multiple_projects_in_budget_family': duplicate_families}


QUOTE_VALIDITY_ERRORS = {
    'quote_validity_settings_invalid': 'El origen contiene una configuración de vigencia inválida.',
    'quote_validity_mismatch': 'El origen contiene un período de vigencia inválido.',
}


def quote_validity_problems(source):
    """Yield the same calendar findings for the audit and the restoration preflight."""
    for (days,) in source.execute('SELECT days FROM quote_validity_settings'):
        try:
            validated_days(days)
        except ValueError:
            yield 'quote_validity_settings_invalid'

    for start, end, days, status in source.execute("""
        SELECT v.valid_from,v.valid_until,v.days,b.status
        FROM budget_quote_validity v JOIN budgets b ON b.id=v.budget_id
    """):
        try:
            expected = validity_dates(start, validated_days(days))
        except ValueError:
            yield 'quote_validity_mismatch'
        else:
            if status != 'Emitido' or (start, end) != expected:
                yield 'quote_validity_mismatch'


def validate_issued_records(source):
    for problem in quote_validity_problems(source):
        raise IssuedSnapshotError(QUOTE_VALIDITY_ERRORS[problem])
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

    if source.execute(f'SELECT 1 {DRAFT_PROJECTS} LIMIT 1').fetchone() is not None:
        raise IssuedSnapshotError('El origen contiene un proyecto asociado a un borrador.')

    with closing(archived_pdf_rows(source)) as documents:
        for status, content, expected in documents:
            if status != 'Emitido':
                raise IssuedSnapshotError('El origen contiene un PDF asociado a un borrador.')
            if not matches_customer_pdf_hash(content, expected):
                raise IssuedSnapshotError('El origen contiene un PDF con huella inválida, formato incorrecto o tamaño excesivo.')

    families = budget_revision_integrity_counts(source)
    if families['budget_revision_lineage']:
        raise IssuedSnapshotError('El origen contiene una revisión con linaje inválido.')
    if families['multiple_projects_in_budget_family']:
        raise IssuedSnapshotError('El origen contiene más de un proyecto en la misma familia de presupuestos.')
