"""Validation shared by live observations and logical snapshot restoration."""

from datetime import datetime, timedelta


class ProjectLogSnapshotError(ValueError):
    """The snapshot contains a project observation the domain cannot preserve."""


def normalize_observation(body):
    if not isinstance(body, str):
        raise ValueError('Ingresa una observación de texto.')
    body = body.replace('\r\n', '\n').replace('\r', '\n').strip()
    if not 1 <= len(body) <= 1000 or any(not (char.isprintable() or char in '\n\t') for char in body):
        raise ValueError('La observación debe tener entre 1 y 1000 caracteres imprimibles.')
    return body


def validate_project_log(source):
    for author, created_at, body in source.execute('SELECT author,created_at,body FROM project_log_entries'):
        if not isinstance(author, str) or not author.strip():
            raise ProjectLogSnapshotError('El origen contiene una entrada de bitácora sin responsable.')
        try:
            date = datetime.fromisoformat(created_at)
        except (TypeError, ValueError):
            raise ProjectLogSnapshotError('El origen contiene una fecha de bitácora inválida.') from None
        if date.utcoffset() != timedelta(0):
            raise ProjectLogSnapshotError('El origen contiene una fecha de bitácora sin hora UTC.')
        try:
            normalized = normalize_observation(body)
        except ValueError:
            raise ProjectLogSnapshotError('El origen contiene una observación de bitácora inválida.') from None
        if normalized != body:
            raise ProjectLogSnapshotError('El origen contiene una observación de bitácora con formato inválido.')
