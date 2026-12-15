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


def project_log_problems(source):
    for author, created_at, body in source.execute('SELECT author,created_at,body FROM project_log_entries'):
        if not isinstance(author, str) or not author.strip():
            yield 'El origen contiene una entrada de bitácora sin responsable.'
            continue
        try:
            date = datetime.fromisoformat(created_at)
        except (TypeError, ValueError):
            yield 'El origen contiene una fecha de bitácora inválida.'
            continue
        if date.utcoffset() != timedelta(0):
            yield 'El origen contiene una fecha de bitácora sin hora UTC.'
            continue
        try:
            normalized = normalize_observation(body)
        except ValueError:
            yield 'El origen contiene una observación de bitácora inválida.'
            continue
        if normalized != body:
            yield 'El origen contiene una observación de bitácora con formato inválido.'


def validate_project_log(source):
    for problem in project_log_problems(source):
        raise ProjectLogSnapshotError(problem)
