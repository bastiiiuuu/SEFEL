"""Cálculo del avance físico a partir de partidas y porcentajes informados."""
from decimal import Decimal, InvalidOperation, localcontext

from business_rules import CALCULATION_PRECISION


def _decimal(value, label):
    if isinstance(value, (bool, float)) or not isinstance(value, (str, int, Decimal)):
        raise ValueError(f'{label}: indica un número decimal válido.')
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
