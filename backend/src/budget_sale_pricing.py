"""Commercial prices use CLP cents and Chile's standard VAT rate."""

import re
from decimal import Decimal, ROUND_HALF_UP, localcontext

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


def percentage_of_direct(amount, direct_cost):
    """Return a display percentage of direct cost; do not change stored amounts."""
    with localcontext(prec=CALCULATION_PRECISION):
        base = Decimal(direct_cost)
        if base == 0:
            return None
        return MONEY.round(Decimal(amount) * 100 / base)


# This calculator requires an explicit tax treatment for every component.  It is
# not advertised to clients until persistence and the editing UI are integrated.
def calculate_classified_sale_pricing(components, overhead, gross_override):
    """Calculate a quote from component costs with explicitly declared tax bases.

    ``creditable_included`` means the component amount includes recoverable VAT.
    ``full_cost`` means its entire recorded amount is an economic cost, including
    any non-recoverable tax. The caller must establish the correct treatment.
    """
    overhead = sale_amount(overhead)
    gross_override = sale_amount(gross_override) if gross_override is not None else None
    categories = ('Material', 'Mano de obra', 'Equipo', 'Herramienta', 'Ingeniería')
    with localcontext(prec=CALCULATION_PRECISION):
        costs = {category: Decimal('0') for category in categories}
        purchase_vat = Decimal('0')
        for component in components:
            original_category = component.get('category')
            category = component.get('cost_category', original_category)
            treatment = component.get('tax_treatment')
            if (category not in costs or treatment not in ('creditable_included', 'full_cost') or
                    (category != original_category and not (original_category == 'Mano de obra' and category == 'Ingeniería'))):
                raise ValueError('Indica la categoría y el tratamiento tributario de cada recurso.')
            try:
                partial = Decimal(component['partial'])
                quantity = Decimal(component['quantity'])
            except (KeyError, ValueError, TypeError, ArithmeticError):
                raise ValueError('Costo o cantidad de recurso inválido.') from None
            if not partial.is_finite() or not quantity.is_finite() or partial < 0 or quantity <= 0:
                raise ValueError('Costo o cantidad de recurso inválido.')
            amount = partial * quantity
            net_cost = amount / (1 + VAT_RATE) if treatment == 'creditable_included' else amount
            costs[category] += net_cost
            purchase_vat += amount - net_cost
        rounded_costs = {key: MONEY.round(value) for key, value in costs.items()}
        direct_cost = sum(rounded_costs.values(), Decimal('0.00'))
        result = calculate_sale_pricing(direct_cost, overhead, gross_override)
        result['calculation_version'] = 'classified-v1'
        result['costs_by_category'] = {key: str(value) for key, value in rounded_costs.items()}
        result['recoverable_purchase_vat'] = str(MONEY.round(purchase_vat))
        return result


def classified_document_lines(lines, pricing):
    """Allocate the saved net direct cost across the quoted lines in cents.

    Cumulative proportional allocation preserves the saved total and keeps
    non-negative subtotals even for many fractional-cent lines.
    """
    with localcontext(prec=CALCULATION_PRECISION):
        components = [{**part, 'quantity': line['quantity']} for line in lines for part in line['components']]
        calculated = calculate_classified_sale_pricing(components, pricing['overhead'], pricing['gross_override'])
        if calculated != pricing:
            raise ValueError('No se pudo verificar el desglose guardado de la cotización.')
        raw = []
        for line in lines:
            quantity = Decimal(line['quantity'])
            unit = sum((Decimal(part['partial']) / (1 + VAT_RATE)
                        if part['tax_treatment'] == 'creditable_included' else Decimal(part['partial'])
                        for part in line['components']), Decimal('0'))
            raw.append(unit * quantity)
        raw_total = sum(raw, Decimal('0'))
        target = Decimal(pricing['direct_cost'])
        if raw_total == 0 and target != 0:
            raise ValueError('El costo directo guardado no coincide con las partidas.')
        cumulative = Decimal('0')
        allocated = Decimal('0.00')
        result = []
        for line, value in zip(lines, raw):
            cumulative += value
            through = MONEY.round(target * cumulative / raw_total) if raw_total else Decimal('0.00')
            subtotal = through - allocated
            allocated = through
            quantity = Decimal(line['quantity'])
            unit = (subtotal / quantity).quantize(Decimal('0.00000000000001'), rounding=ROUND_HALF_UP)
            result.append({'unit_price': format(unit, 'f'), 'subtotal': str(subtotal)})
        return result
