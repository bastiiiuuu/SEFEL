"""Keep a financial write and its replay result in the same transaction."""

import hashlib
import json
import re


class FinancialKeyConflict(ValueError):
    """An already completed request used this key for different data."""


def financial_key(key):
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', key):
        raise ValueError('La clave del reintento debe tener entre 16 y 128 caracteres válidos.')
    return hashlib.sha256(key.encode('ascii')).hexdigest()


def execute_financial_write(store, pid, operation, fields, key_hash, insert):
    from core import now

    if key_hash is not None:
        if type(pid) is not int or not 1 <= pid < 2**63:
            raise ValueError('Proyecto inválido.')
        payload = json.dumps([pid, *fields], ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        fingerprint = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if key_hash is not None:
            store.cost_project(pid)
            previous = store.db.execute(
                'SELECT request_sha256,result_id FROM financial_idempotency WHERE account=? AND operation=? AND key_sha256=?',
                (store.actor, operation, key_hash),
            ).fetchone()
            if previous is not None:
                if previous['request_sha256'] != fingerprint:
                    raise FinancialKeyConflict('La clave ya corresponde a una solicitud distinta.')
                return previous['result_id']
        result = insert(store.cost_project(pid, write=True))
        if key_hash is not None:
            store.db.execute(
                'INSERT INTO financial_idempotency(account,operation,key_sha256,request_sha256,project_id,result_id,created_at) '
                'VALUES(?,?,?,?,?,?,?)', (store.actor, operation, key_hash, fingerprint, pid, result, now()),
            )
    return result
