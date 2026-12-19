"""Preflight validation of the issued records in an offline SQLite snapshot."""
import json
from contextlib import closing
from decimal import Decimal, InvalidOperation
from itertools import groupby

from budget_sale_pricing import SALE_COLUMNS, calculate_classified_sale_pricing, calculate_sale_pricing, sale_amount
from business_rules import decimal_sum
from customer_pdf_integrity import DRAFT_PROJECTS, archived_pdf_rows, matches_customer_pdf_hash
from quote_validity import validated_days, validity_dates


class IssuedSnapshotError(ValueError):
    """An issued record makes an otherwise readable snapshot unsafe to import."""


def _has_project_budget_links(source):
    return source.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_budget_links'"
    ).fetchone() is not None


def project_budget_association_counts(source):
    counts = {
        'project_budget_state_mismatch': source.execute("""SELECT COUNT(*) FROM projects
            WHERE (state='Sin presupuesto' AND budget_id IS NOT NULL)
               OR (state<>'Sin presupuesto' AND budget_id IS NULL)""").fetchone()[0],
    }
    if _has_project_budget_links(source):
        counts['additional_budget_without_base'] = source.execute("""SELECT COUNT(*) FROM project_budget_links l
            JOIN projects p ON p.id=l.project_id WHERE p.budget_id IS NULL""").fetchone()[0]
        counts['budget_assigned_as_base_and_additional'] = source.execute("""SELECT COUNT(*) FROM project_budget_links l
            JOIN projects p ON p.budget_id=l.budget_id""").fetchone()[0]
    return counts


PROJECT_BUDGET_ERRORS = {
    'project_budget_state_mismatch': 'El origen contiene un estado de proyecto incompatible con su presupuesto base.',
    'additional_budget_without_base': 'El origen contiene un presupuesto adicional en un proyecto sin presupuesto base.',
    'budget_assigned_as_base_and_additional': 'El origen contiene un presupuesto vinculado como base y adicional.',
}


def budget_revision_integrity_counts(source):
    """Count invalid revision links and families with more than one project."""
    invalid_lineage = source.execute('''SELECT COUNT(*) FROM budget_revisions r
        JOIN budgets b ON b.id=r.parent_id
        LEFT JOIN budget_revisions parent ON parent.budget_id=r.parent_id
        WHERE b.status<>'Emitido' OR r.root_id<>COALESCE(parent.root_id,r.parent_id)''').fetchone()[0]
    associations = '''SELECT p.id AS project_id, p.budget_id AS budget_id
                      FROM projects p WHERE p.budget_id IS NOT NULL'''
    if _has_project_budget_links(source):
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

    validate_sale_pricing(source)

    if source.execute(f'SELECT 1 {DRAFT_PROJECTS} LIMIT 1').fetchone() is not None:
        raise IssuedSnapshotError('El origen contiene un proyecto asociado a un borrador.')

    for problem, count in project_budget_association_counts(source).items():
        if count:
            raise IssuedSnapshotError(PROJECT_BUDGET_ERRORS[problem])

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


def validate_sale_pricing(source):
    columns = {row[1] for row in source.execute('PRAGMA table_info(budgets)')}
    if not columns.intersection(SALE_COLUMNS):
        return
    error = 'El origen contiene importes de venta incompatibles con el presupuesto.'
    if not columns.issuperset(SALE_COLUMNS):
        raise IssuedSnapshotError(error)
    rows = source.execute('''SELECT b.id,b.status,b.sale_gross_override,b.sale_overhead,b.sale_pricing_snapshot,t.subtotal,l.breakdown,l.quantity,l.unit_price
        FROM budgets b LEFT JOIN budget_lines l ON l.budget_id=b.id AND b.sale_pricing_snapshot IS NOT NULL
        LEFT JOIN issued_totals t ON t.line_id=l.id
        WHERE b.sale_gross_override IS NOT NULL OR b.sale_overhead IS NOT NULL OR b.sale_pricing_snapshot IS NOT NULL
        ORDER BY b.id''')
    for (_, status, gross, overhead, snapshot), lines in groupby(rows, key=lambda row: tuple(row)[:5]):
        try:
            if any(value is not None and sale_amount(value) != value for value in (gross, overhead)):
                raise ValueError(error)
            if status == 'En elaboración' and snapshot is None:
                continue
            if status != 'Emitido' or snapshot is None:
                raise ValueError(error)
            actual = json.loads(snapshot)
            lines = list(lines)
            if isinstance(actual, dict) and actual.get('calculation_version') == 'classified-v1':
                components = []
                for row in lines:
                    parts = json.loads(row[6])
                    if not isinstance(parts, list) or not parts or decimal_sum(part['partial'] for part in parts) != Decimal(row[8]):
                        raise ValueError(error)
                    components.extend({**part, 'quantity': row[7]} for part in parts)
                expected = calculate_classified_sale_pricing(components, overhead or '0', gross)
            else:
                expected = calculate_sale_pricing(decimal_sum(row[5] for row in lines), overhead, gross)
            if actual != expected:
                raise ValueError(error)
        except (ValueError, InvalidOperation, TypeError, KeyError, AttributeError):
            raise IssuedSnapshotError(error) from None
