"""Commercial prices use CLP cents and Chile's standard VAT rate."""

import re
from decimal import Decimal, localcontext

from business_rules import CALCULATION_PRECISION, MONEY


SALE_COLUMNS = ('sale_gross_override', 'sale_overhead', 'sale_pricing_snapshot')
VAT_RATE = Decimal('0.19')


def sale_amount(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,2})?', value):
        raise ValueError('Indica el importe en pesos como texto con hasta dos decimales y punto decimal.')
    return str(MONEY.round(Decimal(value)))


def calculate_sale_pricing(direct_cost, overhead, gross_override):
    with localcontext(prec=CALCULATION_PRECISION):
        overhead = Decimal(overhead or '0.00')
        tax_factor = 1 + VAT_RATE
        gross = Decimal(gross_override) if gross_override is not None else MONEY.round((direct_cost + overhead) * tax_factor)
        net = MONEY.round(gross / tax_factor)
        return {
            'direct_cost': str(direct_cost), 'overhead': str(overhead),
            'profit': str(net - direct_cost - overhead), 'net': str(net),
            'vat': str(gross - net), 'gross_total': str(gross),
            'vat_rate': str(VAT_RATE), 'gross_override': gross_override,
        }
