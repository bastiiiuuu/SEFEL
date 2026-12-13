"""Cálculo del avance físico a partir de partidas y porcentajes informados."""
from decimal import Decimal, InvalidOperation, localcontext

from business_rules import CALCULATION_PRECISION


def _decimal(value, label):
    if isinstance(value, (bool, float)) or not isinstance(value, (str, int, Decimal)):
        raise ValueError(f'{label}: indica un número decimal válido.')
    if len(str(value)) > 40:
        raise ValueError(f'{label}: número demasiado extenso.')
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f'{label}: indica un número decimal válido.') from error
    if not number.is_finite():
        raise ValueError(f'{label}: indica un número decimal finito.')
    return number


def weighted_progress(lines):
    """Ponderar por costo directo contractual; nunca estimar un avance no informado.

    Cada partida aporta su cantidad multiplicada por el precio unitario histórico.
    Sin partidas, avance sin informar o costo total cero no existe porcentaje general.
    """
    with localcontext(prec=CALCULATION_PRECISION):
        total = Decimal(0)
        progressed = Decimal(0)
        seen = False
        incomplete = False
        for line in lines:
            seen = True
            quantity = _decimal(line['quantity'], 'Cantidad')
            unit_price = _decimal(line['unit_price'], 'Precio unitario')
            if quantity < 0 or unit_price < 0:
                raise ValueError('La ponderación requiere cantidades y precios no negativos.')
            if line.get('progress') is None:
                incomplete = True
                continue
            progress = _decimal(line['progress'], 'Avance')
            if not 0 <= progress <= 100:
                raise ValueError('El avance debe estar entre 0 y 100.')
            weight = quantity * unit_price
            total += weight
            progressed += weight * progress
        if not seen or incomplete or total == 0:
            return None
        return progressed / total


def progress_snapshot_problems(source):
    """Contar entradas incompatibles sin exponer datos del respaldo."""
    from datetime import datetime, timedelta
    import re
    from project_log_integrity import normalize_observation

    exists = source.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_progress_entries'").fetchone()
    if not exists:
        return 0
    rows = source.execute(
        'SELECT e.account,e.created_at,e.progress,e.observation,p.budget_id,l.budget_id '
        'FROM project_progress_entries e LEFT JOIN projects p ON p.id=e.project_id '
        'LEFT JOIN budget_lines l ON l.id=e.budget_line_id')
    invalid = 0
    for account, created_at, progress, observation, project_budget, line_budget in rows:
        try:
            if project_budget is None or line_budget is None or project_budget != line_budget:
                raise ValueError('El avance físico no pertenece al presupuesto del proyecto.')
            if account is not None and (not isinstance(account, str) or not account.strip()
                                        or len(account) > 180 or any(not c.isprintable() for c in account)):
                raise ValueError('El avance físico contiene una cuenta inválida.')
            try:
                timestamp = datetime.fromisoformat(created_at)
            except (TypeError, ValueError):
                raise ValueError('El avance físico contiene una fecha inválida.') from None
            if timestamp.utcoffset() != timedelta(0):
                raise ValueError('El avance físico requiere una fecha UTC.')
            if not isinstance(progress, str) or not re.fullmatch(r'\d{1,12}(?:\.\d{1,4})?', progress) or Decimal(progress) > 100:
                raise ValueError('El avance físico contiene un porcentaje inválido.')
            if not isinstance(observation, str) or (observation and normalize_observation(observation) != observation):
                raise ValueError('El avance físico contiene una observación inválida.')
        except ValueError:
            invalid += 1
    return invalid


def validate_progress_snapshot(source):
    """Impedir restaurar avances corruptos."""
    if progress_snapshot_problems(source):
        raise ValueError('El origen contiene registros de avance físico inválidos.')
