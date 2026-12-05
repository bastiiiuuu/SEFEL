"""Compare explicitly recorded offers using the catalogue's monetary precision."""

import re
from decimal import Decimal, ROUND_HALF_UP, localcontext

from business_rules import CALCULATION_PRECISION, decimal_text
from sodimac_reference import reference_unit_factor


PRICE_BASES = ('neto', 'total', 'sin_confirmar')


def currency_code(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z]{3}', value.strip()):
        raise ValueError('Indica la moneda con un código de tres letras.')
    return value.strip().upper()


def offer_unit_price(published_price, package_quantity, package_unit, target_unit):
    factor = Decimal(1) if package_unit == target_unit else reference_unit_factor(package_unit, target_unit)
    if factor is None:
        return None
    with localcontext(prec=CALCULATION_PRECISION):
        return Decimal(published_price) / (Decimal(package_quantity) * factor)


def comparison_details(offer, target_unit, resource_active):
    unit_price = offer_unit_price(offer['published_price'], offer['package_quantity'], offer['package_unit'], target_unit)
    comparison_key = None
    catalog_price = None
    status = 'disponible'
    if not resource_active or not offer['supplier_active']:
        status = 'inactiva'
    elif unit_price is None:
        status = 'unidad_incompatible'
    elif offer['price_basis'] == 'sin_confirmar':
        status = 'base_sin_confirmar'
    else:
        comparison_key = [offer['currency'], offer['price_basis'], target_unit]
        if offer['currency'] == 'CLP':
            rounded_price = unit_price.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
            if 0 < rounded_price <= Decimal('1000000000'):
                catalog_price = decimal_text(rounded_price)
            else:
                status = 'fuera_de_escala'
        else:
            status = 'moneda_distinta'
    return {**offer, 'target_unit': target_unit, 'status': status, 'comparison_key': comparison_key,
            'normalized_price': decimal_text(unit_price) if unit_price is not None else None,
            'catalog_price': catalog_price}
