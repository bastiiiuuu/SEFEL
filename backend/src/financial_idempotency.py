"""Keep a financial write and its replay result in the same transaction."""

import hashlib
import json
import re
from contextlib import closing


class FinancialKeyConflict(ValueError):
    """An already completed request used this key for different data."""


class FinancialConfirmationError(ValueError):
    """A recorded confirmation disagrees with its financial movement."""


CONFIRMATIONS = """
    SELECT f.account,f.operation,f.key_sha256,f.request_sha256,f.project_id,f.result_id,
        COALESCE(e.project_id,c.project_id) AS result_project,
        COALESCE(e.account,c.account) AS result_account,
        COALESCE(e.category,c.category) AS category,
        COALESCE(e.description,c.description) AS description,
        COALESCE(e.amount,c.amount) AS amount,e.date AS expense_date,e.reference,l.commitment_id
    FROM financial_idempotency f
    LEFT JOIN project_expenses e ON f.operation='add_expense' AND e.id=f.result_id
    LEFT JOIN expense_commitments l ON l.expense_id=e.id
    LEFT JOIN project_commitments c ON f.operation='add_commitment' AND c.id=f.result_id
"""


def _request_fingerprint(pid, fields):
    payload = json.dumps([pid, *fields], ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _matches_movement(record):
    if (record['result_project'] is None or record['result_account'] is None
            or record['project_id'] != record['result_project'] or record['account'] != record['result_account']
            or not isinstance(record['key_sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', record['key_sha256'])):
        return False
    if record['operation'] == 'add_expense':
        fields = (record['category'], record['expense_date'], record['description'], record['amount'],
                  record['reference'], record['commitment_id'])
    elif record['operation'] == 'add_commitment':
        fields = (record['category'], record['description'], record['amount'])
    else:
        return False
    try:
        return _request_fingerprint(record['project_id'], fields) == record['request_sha256']
    except (ValueError, TypeError):
        return False


def financial_confirmation_checks(source):
    with closing(source.execute(CONFIRMATIONS)) as cursor:
        columns = [column[0] for column in cursor.description]
        for row in cursor:
            yield _matches_movement(dict(zip(columns, row)))


def validate_financial_confirmations(source):
    with closing(financial_confirmation_checks(source)) as checks:
        if not all(checks):
            raise FinancialConfirmationError('El origen contiene una confirmación financiera que no coincide con su movimiento.')


def financial_key(key):
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', key):
        raise ValueError('La clave del reintento debe tener entre 16 y 128 caracteres válidos.')
    return hashlib.sha256(key.encode('ascii')).hexdigest()


def execute_financial_write(store, pid, operation, fields, key_hash, insert):
    from core import now

    if key_hash is not None:
        if type(pid) is not int or not 1 <= pid < 2**63:
            raise ValueError('Proyecto inválido.')
        fingerprint = _request_fingerprint(pid, fields)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if key_hash is not None:
            store.cost_project(pid)
            with closing(store.db.execute(
                CONFIRMATIONS + ' WHERE f.account=? AND f.operation=? AND f.key_sha256=?',
                (store.actor, operation, key_hash),
            )) as cursor:
                previous = cursor.fetchone()
            if previous is not None:
                if previous['request_sha256'] != fingerprint:
                    raise FinancialKeyConflict('La clave ya corresponde a una solicitud distinta.')
                if not _matches_movement(previous):
                    raise FinancialConfirmationError('La confirmación financiera no coincide con el movimiento registrado.')
                return previous['result_id']
        result = insert(store.cost_project(pid, write=True))
        if key_hash is not None:
            store.db.execute(
                'INSERT INTO financial_idempotency(account,operation,key_sha256,request_sha256,project_id,result_id,created_at) '
                'VALUES(?,?,?,?,?,?,?)', (store.actor, operation, key_hash, fingerprint, pid, result, now()),
            )
    return result
