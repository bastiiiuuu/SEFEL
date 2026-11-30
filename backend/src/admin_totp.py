"""Administrative second factors for the API session database."""

import hashlib
import hmac
import re
import secrets

from cryptography.fernet import Fernet

ADMIN_ROLES = frozenset(('Administrador principal', 'Administrador'))

SCHEMA = """
CREATE TABLE IF NOT EXISTS administrative_factor_attempts (
    account TEXT PRIMARY KEY,
    window INTEGER NOT NULL,
    attempts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS administrative_totp (
    account TEXT PRIMARY KEY,
    encrypted_secret BLOB NOT NULL,
    last_step INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS administrative_recovery (
    account TEXT NOT NULL,
    digest BLOB NOT NULL,
    PRIMARY KEY (account, digest)
);
"""


def totp(secret, step):
    digest = hmac.digest(secret, step.to_bytes(8, 'big'), 'sha1')
    offset = digest[-1] & 15
    numeric = int.from_bytes(digest[offset:offset + 4], 'big') & 0x7fffffff
    return f'{numeric % 1_000_000:06d}'


def recovery_digest(code):
    return hashlib.sha256(code.strip().lower().encode('ascii')).digest()


def enroll(db, cipher, account, secret, verified_step):
    """Replace private enrollment and revoke old sessions in one transaction."""
    codes = [secrets.token_hex(16) for _ in range(8)]
    db.execute('BEGIN IMMEDIATE')
    db.execute(
        'INSERT INTO administrative_totp VALUES(?,?,?) ON CONFLICT(account) DO UPDATE SET '
        'encrypted_secret=excluded.encrypted_secret,last_step=excluded.last_step',
        (account, cipher.encrypt(secret), verified_step),
    )
    db.execute('DELETE FROM administrative_recovery WHERE account=?', (account,))
    db.executemany('INSERT INTO administrative_recovery VALUES(?,?)',
                   [(account, recovery_digest(code)) for code in codes])
    db.execute('DELETE FROM sessions WHERE account=?', (account,))
    db.execute('DELETE FROM administrative_factor_attempts WHERE account=?', (account,))
    return codes


def allow_factor_attempt(db, account, timestamp):
    window = int(timestamp) // 60
    db.execute('BEGIN IMMEDIATE')
    db.execute(
        'INSERT INTO administrative_factor_attempts VALUES(?,?,1) ON CONFLICT(account) DO UPDATE SET '
        'attempts=CASE WHEN window=excluded.window THEN attempts+1 ELSE 1 END,window=excluded.window',
        (account, window),
    )
    return db.execute('SELECT attempts FROM administrative_factor_attempts WHERE account=?',
                      (account,)).fetchone()[0] <= 5


def consume_factor(db, cipher: Fernet, account, code, timestamp):
    if not code:
        return False
    db.execute('BEGIN IMMEDIATE')
    record = db.execute('SELECT encrypted_secret,last_step FROM administrative_totp WHERE account=?',
                        (account,)).fetchone()
    if record is None:
        return False
    if re.fullmatch(r'[0-9]{6}', code):
        secret = cipher.decrypt(record[0])
        current = int(timestamp) // 30
        for step in (current, current - 1):
            if step > record[1] and hmac.compare_digest(totp(secret, step), code):
                db.execute('UPDATE administrative_totp SET last_step=? WHERE account=?',
                           (step, account))
                return True
    elif re.fullmatch(r'[0-9a-fA-F]{32}', code):
        deleted = db.execute('DELETE FROM administrative_recovery WHERE account=? AND digest=?',
                             (account, recovery_digest(code)))
        return deleted.rowcount == 1
    return False
