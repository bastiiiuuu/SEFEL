"""Transactional password resets for enrolled workers in MariaDB."""
import hashlib
import re
import secrets
import time

from workers import password_material


RESET_TTL_SECONDS = 900
INVALID_RESET = 'El código de restablecimiento es inválido o expiró.'


def issue_password_reset(store, worker_id, *, clock=time.time):
    if type(worker_id) is not int or worker_id <= 0:
        raise ValueError('Expediente inválido.')
    with store.db:
        store.guard('security')
        worker = store.db.execute('''
            SELECT w.account, w.auth_epoch, u.role
            FROM worker_enrollment w JOIN users u ON u.name=w.account
            WHERE w.id=? AND w.state='active'
        ''', (worker_id,)).fetchone()
        if worker is None:
            raise ValueError('Selecciona un trabajador activo.')
        if worker['account'] == store.actor or store.is_installation_owner(worker['account']):
            raise PermissionError('La cuenta propia o propietaria está protegida.')
        if worker['role'] == 'Administrador' and not store.is_installation_owner(store.actor):
            raise PermissionError('Solo el propietario administra perfiles técnicos.')

        code = secrets.token_urlsafe(32)
        expires_at = int(clock()) + RESET_TTL_SECONDS
        store.db.execute('DELETE FROM worker_password_resets WHERE worker_id=?', (worker_id,))
        store.db.execute('''
            INSERT INTO worker_password_resets(worker_id, code_digest, expires_at, issued_epoch)
            VALUES (?,?,?,?)
        ''', (worker_id, hashlib.sha256(code.encode('ascii')).digest(), expires_at, worker['auth_epoch']))
        store.event('emitir código de restablecimiento', detail=f'expediente {worker_id}')
    return {'code': code, 'expires_at': expires_at}


def redeem_password_reset(store, code, new_password, *, clock=time.time):
    if not isinstance(code, str) or re.fullmatch(r'[A-Za-z0-9_-]{43}', code) is None:
        raise ValueError(INVALID_RESET)
    digest = hashlib.sha256(code.encode('ascii')).digest()
    with store.db:
        worker = store.db.execute('''
            SELECT r.worker_id, w.account
            FROM worker_password_resets r JOIN worker_enrollment w ON w.id=r.worker_id
            WHERE r.code_digest=? AND r.expires_at>? AND w.state='active' AND w.auth_epoch=r.issued_epoch
        ''', (digest, clock())).fetchone()
        if worker is None:
            raise ValueError(INVALID_RESET)
        salt, password_hash, iterations = password_material(new_password)
        deleted = store.db.execute('DELETE FROM worker_password_resets WHERE code_digest=? AND expires_at>?',
                                   (digest, clock())).rowcount
        if deleted != 1:
            raise ValueError(INVALID_RESET)

        store.db.execute('UPDATE users SET salt=?,digest=?,iterations=? WHERE name=?',
                         (salt, password_hash, iterations, worker['account']))
        store.db.execute('UPDATE worker_enrollment SET auth_epoch=auth_epoch+1 WHERE id=?', (worker['worker_id'],))
        store.event('restablecer contraseña de trabajador', account=worker['account'])
