"""Worker enrollment and the installation owner's privilege boundary."""
import hashlib
import hmac
import re
import secrets
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS installation_owner (
    id INTEGER PRIMARY KEY CHECK(id=1),
    account TEXT NOT NULL UNIQUE REFERENCES users(name),
    auth_epoch INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS worker_enrollment (
    id INTEGER PRIMARY KEY,
    rut TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,
    invite_hash BLOB,
    expires REAL NOT NULL,
    first_name TEXT,
    last_name TEXT,
    email TEXT,
    password_salt BLOB,
    password_digest BLOB,
    iterations INTEGER,
    account TEXT UNIQUE REFERENCES users(name),
    auth_epoch INTEGER NOT NULL DEFAULT 0,
    authorized_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""
GENERIC_RESPONSE = 'Si la autorización y la invitación son válidas, la solicitud quedará pendiente.'
WORKER_ROLES = ('Cargo Mayor', 'Jefe de Terreno')


def normalize_rut(value):
    from business_rules import rut

    if not isinstance(value, str) or not re.fullmatch(
        r'(?:[0-9]{1,8}|[0-9]{1,2}(?:\.[0-9]{3}){1,2})-?[0-9kK]', value.strip()
    ):
        raise ValueError('Ingresa un RUT válido.')
    compact = value.strip().replace('.', '').replace('-', '')
    return rut(f'{compact[:-1]}-{compact[-1]}')


def password_material(password):
    from core import ITERATIONS

    if not isinstance(password, str) or not 14 <= len(password) <= 128:
        raise ValueError('La contraseña debe tener entre 14 y 128 caracteres.')
    if password.casefold() in {'passwordpassword', 'contraseñacontraseña', '12345678901234'}:
        raise ValueError('Elige una contraseña menos común.')
    salt = secrets.token_bytes(16)
    return salt, hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITERATIONS), ITERATIONS


class Workers:
    def has_installation_owner(self):
        return bool(self.db.execute('SELECT 1 FROM installation_owner WHERE id=1').fetchone())

    def is_installation_owner(self, name):
        return bool(self.db.execute('SELECT 1 FROM installation_owner WHERE account=?', (name,)).fetchone())

    def initialize_owner(self, name, password, *, rut_value=None, full_name=None):
        from core import required

        name = required(name, 'Usuario', 60).casefold()
        if not re.fullmatch(r'[a-z][a-z0-9._-]{2,59}', name):
            raise ValueError('Usa un nombre de usuario válido para el propietario.')
        owner_rut = normalize_rut(rut_value) if rut_value is not None else None
        owner_name = required(full_name, 'Nombre', 100) if owner_rut is not None else None
        salt, digest, iterations = password_material(password)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.has_users():
                raise ValueError('La instalación ya tiene cuentas.')
            self.db.execute(
                'INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                (name, salt, digest, iterations, 'Administrador'),
            )
            self.db.execute('INSERT INTO installation_owner(id,account) VALUES(1,?)', (name,))
            if owner_rut is not None:
                from core import now

                self.db.execute(
                    'INSERT INTO worker_enrollment(rut,state,expires,first_name,account,authorized_by,created_at) '
                    'VALUES(?,?,?,?,?,?,?)',
                    (owner_rut, 'active', 0, owner_name, name, name, now()),
                )
            self.event('inicializar propietario', account=name)

    def authorize_worker(self, rut_value):
        from core import now

        self.guard('security')
        rut = normalize_rut(rut_value)
        invitation = secrets.token_urlsafe(32)
        digest = hashlib.sha256(invitation.encode()).digest()
        expires = time.time() + 86400
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.guard('security')
            previous = self.db.execute('SELECT id,state FROM worker_enrollment WHERE rut=?', (rut,)).fetchone()
            if previous and previous['state'] not in ('revoked', 'rejected', 'authorized'):
                raise ValueError('El trabajador tiene una solicitud o cuenta vinculada.')
            if previous:
                self.db.execute(
                    'UPDATE worker_enrollment SET state=?,invite_hash=?,expires=?,authorized_by=?,created_at=? WHERE id=?',
                    ('authorized', digest, expires, self.actor, now(), previous['id']),
                )
            else:
                self.db.execute(
                    'INSERT INTO worker_enrollment(rut,state,invite_hash,expires,authorized_by,created_at) VALUES(?,?,?,?,?,?)',
                    (rut, 'authorized', digest, expires, self.actor, now()),
                )
            self.event('autorizar registro')
        return {'invitation': invitation, 'expires': expires}

    def submit_worker(self, rut_value, invitation, first_name, last_name, email, password):
        from business_rules import rut as validate_rut
        from core import now, required

        rut = validate_rut(required(rut_value, 'RUT', 15))
        first_name = required(first_name, 'Nombres', 100)
        last_name = required(last_name, 'Apellidos', 100)
        for label, name in (('Nombres', first_name), ('Apellidos', last_name)):
            if sum(character.isalpha() for character in name) < 2:
                raise ValueError(f'{label}: ingresa al menos dos letras.')
        email = required(email, 'Correo', 180)
        local, _, _ = email.partition('@')
        if not re.search(r'[A-Za-z]', local) or not re.fullmatch(
            r"[A-Za-z0-9_+%'-]+(?:\.[A-Za-z0-9_+%'-]+)*@"
            r'(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}',
            email,
        ):
            raise ValueError('Ingresa un correo válido, por ejemplo nombre@empresa.cl.')
        salt, digest, iterations = password_material(password)
        supplied = hashlib.sha256(invitation.encode()).digest() if invitation is not None else None
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if supplied is None:
                previous = self.db.execute(
                    'SELECT id,state FROM worker_enrollment WHERE rut=?', (rut,),
                ).fetchone()
                values = ('pending', first_name, last_name, email, salt, digest, iterations)
                if previous is None:
                    self.db.execute(
                        'INSERT INTO worker_enrollment(state,first_name,last_name,email,password_salt,'
                        'password_digest,iterations,rut,expires,authorized_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                        (*values, rut, 0, '', now()),
                    )
                    self.event('solicitud abierta de trabajador recibida', account='sin sesión')
                elif previous['state'] in ('authorized', 'revoked'):
                    self.db.execute(
                        'UPDATE worker_enrollment SET state=?,first_name=?,last_name=?,email=?,password_salt=?,'
                        'password_digest=?,iterations=?,invite_hash=NULL,expires=0,authorized_by=?,created_at=? WHERE id=?',
                        (*values, '', now(), previous['id']),
                    )
                    self.event('solicitud abierta de trabajador recibida', account='sin sesión')
                return {'message': 'Recibimos tus datos. Administración revisará las solicitudes nuevas. Si ya tienes una solicitud o cuenta, consulta su estado con Administración.'}
            row = self.db.execute(
                'SELECT id,invite_hash,expires FROM worker_enrollment WHERE rut=? AND state=?',
                (rut, 'authorized'),
            ).fetchone()
            candidate = row['invite_hash'] if row else bytes(32)
            if hmac.compare_digest(candidate, supplied) and row and row['expires'] > time.time():
                self.db.execute(
                    'UPDATE worker_enrollment SET state=?,invite_hash=NULL,first_name=?,last_name=?,email=?,'
                    'password_salt=?,password_digest=?,iterations=? WHERE id=?',
                    ('pending', first_name, last_name, email, salt, digest, iterations, row['id']),
                )
                self.event('solicitud de trabajador recibida')
        return {'message': GENERIC_RESPONSE}

    def worker_records(self):
        self.guard('security')
        rows = [dict(row) for row in self.db.execute(
            'SELECT w.id,w.rut,w.state,w.first_name,w.last_name,w.email,w.expires,w.account,'
            'w.created_at,u.role FROM worker_enrollment w LEFT JOIN users u ON u.name=w.account '
            'WHERE NOT EXISTS (SELECT 1 FROM installation_owner o WHERE o.account=w.account) ORDER BY w.id DESC'
        ).fetchall()]
        now = time.time()
        for row in rows:
            row['invitation_active'] = row['state'] == 'authorized' and row['expires'] > now
        return rows

    def review_worker(self, worker_id, action, role=None):
        self.guard('security')
        if type(worker_id) is not int or action not in ('approve', 'reject', 'revoke', 'disable', 'enable', 'role', 'revoke_sessions'):
            raise ValueError('Acción inválida.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.guard('security')
            row = self.db.execute('SELECT * FROM worker_enrollment WHERE id=?', (worker_id,)).fetchone()
            if not row:
                raise ValueError('Solicitud no disponible.')
            state = row['state']
            account = row['account']
            if account and (account == self.actor or self.is_installation_owner(account)):
                raise PermissionError('La cuenta propia o propietaria está protegida.')
            owner = self.is_installation_owner(self.actor)
            existing = self.db.execute('SELECT role FROM users WHERE name=?', (account,)).fetchone() if account else None
            if existing and existing['role'] == 'Administrador' and not owner:
                raise PermissionError('Solo el propietario administra perfiles técnicos.')
            profiles = WORKER_ROLES + (('Administrador',) if owner else ())
            if action in ('approve', 'role') and role not in profiles:
                raise ValueError('Selecciona un perfil autorizado.')
            transitions = {
                'approve': ('pending', 'active'), 'reject': ('pending', 'rejected'),
                'revoke': ('authorized', 'revoked'), 'disable': ('active', 'disabled'),
                'enable': ('disabled', 'active'), 'role': ('active', 'active'),
                'revoke_sessions': ('active', 'active'),
            }
            start, end = transitions[action]
            if state != start:
                raise ValueError('La solicitud cambió de estado. Actualiza el listado.')
            if action == 'approve':
                account = 'trabajador-' + secrets.token_hex(12)
                self.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                (account, row['password_salt'], row['password_digest'], row['iterations'], role))
            elif action == 'role':
                self.db.execute('UPDATE users SET role=? WHERE name=?', (role, account))
            self.db.execute(
                'UPDATE worker_enrollment SET state=?,account=?,invite_hash=NULL,password_salt=NULL,'
                'password_digest=NULL,iterations=NULL,auth_epoch=auth_epoch+1 WHERE id=?',
                (end, account, worker_id),
            )
            self.event('gestionar trabajador', detail=f'{action} / expediente {worker_id}')
        return {'account': account, 'state': end}

    def worker_login_account(self, identifier):
        try:
            rut = normalize_rut(identifier)
        except ValueError:
            return None if re.fullmatch(r'[0-9.kK-]+', identifier) and '-' in identifier else identifier
        row = self.db.execute('SELECT account FROM worker_enrollment WHERE rut=? AND state=?',
                              (rut, 'active')).fetchone()
        return row['account'] if row else None

    def worker_epoch(self, account):
        owner = self.db.execute('SELECT auth_epoch FROM installation_owner WHERE account=?', (account,)).fetchone()
        if owner:
            return owner['auth_epoch']
        row = self.db.execute('SELECT auth_epoch FROM worker_enrollment WHERE account=?', (account,)).fetchone()
        return row['auth_epoch'] if row else 0

    def recover_installation_owner(self, password):
        salt, digest, iterations = password_material(password)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            owner = self.db.execute('SELECT account FROM installation_owner WHERE id=1').fetchone()
            if not owner:
                raise ValueError('La base no contiene una cuenta propietaria.')
            self.db.execute(
                'UPDATE users SET salt=?,digest=?,iterations=?,failures=0,locked_until=0 WHERE name=?',
                (salt, digest, iterations, owner['account']),
            )
            self.db.execute('UPDATE installation_owner SET auth_epoch=auth_epoch+1 WHERE id=1')
            self.event('recuperar propietario desde consola privada', account=owner['account'])

    def worker_is_disabled(self, account):
        return bool(self.db.execute('SELECT 1 FROM worker_enrollment WHERE account=? AND state=?',
                                    (account, 'disabled')).fetchone())
