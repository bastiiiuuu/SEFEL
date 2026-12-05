"""Validate approval history in an offline SQLite snapshot."""

from collections import Counter
from contextlib import closing


class ExpenseReviewSnapshotError(ValueError):
    """A restored expense review would violate a workflow invariant."""


REVIEW_ERRORS = {
    'expense_review_same_author': 'El origen contiene un gasto revisado por la misma cuenta que lo registró.',
    'expense_review_invalid_metadata': 'El origen contiene una revisión con estado, responsable, fecha o motivo inválido.',
    'expense_review_pending_on_finalized_project': 'El origen contiene un gasto pendiente en un proyecto finalizado.',
    'expense_review_rejected_and_voided': 'El origen contiene un gasto rechazado y anulado.',
}


def _filled(value):
    return isinstance(value, str) and bool(value.strip())


def expense_review_problems(source):
    errors = Counter()
    query = """SELECT r.status,r.reviewed_by,r.reviewed_at,r.reason,e.account,e.void_reason,p.state
        FROM expense_reviews r JOIN project_expenses e ON e.id=r.expense_id
        JOIN projects p ON p.id=e.project_id"""
    with closing(source.execute(query)) as reviews:
        for status, reviewer, reviewed_at, reason, account, void_reason, project_state in reviews:
            if reviewer is not None and reviewer == account:
                errors['expense_review_same_author'] += 1

            if status == 'pendiente':
                if reviewer is not None or reviewed_at is not None or reason != '':
                    errors['expense_review_invalid_metadata'] += 1
                if project_state == 'Proyecto Finalizado' and void_reason is None:
                    errors['expense_review_pending_on_finalized_project'] += 1
            elif (status not in ('aprobado', 'rechazado') or not _filled(reviewer) or not _filled(reviewed_at)
                  or (status == 'rechazado' and not _filled(reason))):
                errors['expense_review_invalid_metadata'] += 1

            if status == 'rechazado' and void_reason is not None:
                errors['expense_review_rejected_and_voided'] += 1
    return errors


def validate_expense_reviews(source):
    problems = expense_review_problems(source)
    for key, message in REVIEW_ERRORS.items():
        if problems[key]:
            raise ExpenseReviewSnapshotError(message)
