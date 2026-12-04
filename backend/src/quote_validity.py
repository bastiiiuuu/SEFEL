"""Calendar windows for issuance with an explicitly confirmed start date."""

from datetime import date, timedelta

from business_rules import iso_date


DEFAULT_QUOTE_VALIDITY_DAYS = 30
MAX_CALENDAR_DAYS = date.max.toordinal()


def validated_days(value, *, minimum=1):
    if type(value) is not int or not minimum <= value <= MAX_CALENDAR_DAYS:
        raise ValueError('Indica una cantidad de días válida para el calendario.')
    return value


def validity_dates(valid_from, days):
    start = date.fromisoformat(iso_date(valid_from))
    try:
        last_day = start + timedelta(days=days - 1)
    except OverflowError as error:
        raise ValueError('La vigencia supera el rango de fechas permitido.') from error
    return start.isoformat(), last_day.isoformat()


def validity_status(period, as_of, warning_days):
    days_remaining = (date.fromisoformat(period['valid_until']) - as_of).days
    if days_remaining < 0:
        status = 'vencida'
    elif as_of.isoformat() < period['valid_from']:
        status = 'programada'
    elif days_remaining <= warning_days:
        status = 'vence_pronto'
    else:
        status = 'vigente'
    return {**period, 'status': status, 'days_remaining': days_remaining}
