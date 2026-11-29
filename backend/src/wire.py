"""Explicit JSON representations for exact money and immutable PDF bytes."""
import base64
from decimal import Decimal, InvalidOperation


def encode(value):
    if isinstance(value,Decimal):return {'$decimal':str(value)}
    if isinstance(value,bytes):return {'$bytes':base64.b64encode(value).decode('ascii')}
    if isinstance(value,dict):return {k:encode(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [encode(v) for v in value]
    return value


def decode(value):
    if isinstance(value,dict):
        if set(value)=={'$decimal'}:
            try:
                text=value['$decimal']
                if not isinstance(text,str) or len(text)>100:raise ValueError()
                number=Decimal(text)
                if not number.is_finite():raise ValueError()
                return number
            except (InvalidOperation,TypeError,ValueError):
                raise ValueError('Decimal inválido.') from None
        if set(value)=={'$bytes'}:return base64.b64decode(value['$bytes'],validate=True)
        return {k:decode(v) for k,v in value.items()}
    if isinstance(value,list):return [decode(v) for v in value]
    return value
