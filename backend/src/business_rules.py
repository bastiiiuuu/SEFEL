import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext
from math import prod


# Four bounded inputs can require 56 significant digits before rounding:
# up to 36 integer and 20 fractional places, plus headroom for sums.
CALCULATION_PRECISION = 64
UNIT_ALIASES = {'m2': 'm²', 'm3': 'm³'}


def catalog_unit_key(unit):
    unit = unit.strip().casefold()
    return UNIT_ALIASES.get(unit, unit)


def decimal_product(*values):
    with localcontext(prec=CALCULATION_PRECISION):
        return prod(map(Decimal, values), start=Decimal(1))


def decimal_sum(values):
    with localcontext(prec=CALCULATION_PRECISION):
        return sum(map(Decimal, values), Decimal('0.00'))


def decimal_text(value):
    return format(value, 'f')


class MoneyStrategy:
    def round(self, value):
        with localcontext(prec=CALCULATION_PRECISION):
            return Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def format(self, value):
        formatted = f'{self.round(value):,.2f}'
        return '$ ' + formatted.translate(str.maketrans({',': '.', '.': ','}))


MONEY = MoneyStrategy()


def rut(value):
    if not isinstance(value,str):
        raise ValueError('RUT: ingresa texto con cuerpo y dígito verificador.')
    value = value.strip().upper()
    if not value:
        return ''
    if not re.fullmatch(r'(?:\d{1,8}|\d{1,2}(?:\.\d{3}){2})-[0-9K]', value):
        raise ValueError('RUT: usa el formato 12345678-5 o 12.345.678-5.')
    body, digit = value.replace('.', '').split('-')
    if int(body) == 0:
        raise ValueError('RUT inválido.')
    total = sum(int(number) * (2 + index % 6) for index, number in enumerate(reversed(body)))
    expected = 11 - total % 11
    if digit != ('0' if expected == 11 else 'K' if expected == 10 else str(expected)):
        raise ValueError('RUT: dígito verificador incorrecto.')
    return str(int(body)) + '-' + digit


def code_value(value):
    value = str(value).strip().upper()
    if not re.fullmatch(r'[A-Z0-9]+(?:[._/-][A-Z0-9]+)*', value) or len(value) > 30:
        raise ValueError('Código: máximo 30 caracteres; letras, números y separadores . _ / - entre segmentos.')
    return value


class ApplicationFacade:
    def __init__(self, store):
        self.store = store

    def issue_document(self, budget_id, path):
        from documents import customer_pdf
        if self.store.budget(budget_id)['status'] == 'En elaboración':
            self.store.issue(budget_id)
        try:
            customer_pdf(self.store, budget_id, path)
        except (OSError,ValueError) as error:
            raise ValueError('El presupuesto ya está emitido y conserva sus datos. No se pudo guardar el PDF en el destino. Vuelve a abrir este presupuesto y usa PDF para cliente / Imprimir para recuperarlo en otra ubicación.') from error



def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Fecha inválida. Usa AAAA-MM-DD.')
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError('Fecha inválida. Usa una fecha existente AAAA-MM-DD.') from None
    return value
