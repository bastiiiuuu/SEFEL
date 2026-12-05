"""Consulta acotada del catálogo público; nunca escribe costos del negocio."""
import json
import re
import sqlite3
from datetime import datetime,timezone
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request,build_opener,HTTPRedirectHandler

from business_rules import CALCULATION_PRECISION, decimal_sum

MAX_BYTES=8_000_000
ALLOWED_UNITS = {'kg', 'g', 'un', 'm', 'm²', 'm³', 'l', 'saco'}
UNIT_CONVERSIONS = {
    **{(unit, unit): Decimal('1') for unit in ALLOWED_UNITS},
    ('g', 'kg'): Decimal('0.001'),
    ('kg', 'g'): Decimal('1000'),
}
UNIT_ALIASES = {'m2': 'm²', 'm3': 'm³'}


def reference_unit_factor(package_unit, target_unit):
    package = UNIT_ALIASES.get(package_unit, package_unit)
    target = UNIT_ALIASES.get(target_unit, target_unit)
    return UNIT_CONVERSIONS.get((package, target))


class ControlledSampleSource:
    """Fuente controlada sin red para pruebas locales con muestras verificadas."""

    def __init__(self, samples_by_url):
        self._samples = dict(samples_by_url)

    def fetch(self, url):
        validate_url(url)
        if url not in self._samples:
            raise ValueError('Muestra controlada no registrada para la URL solicitada.')
        return json.loads(json.dumps(self._samples[url]))


def positive_reference_decimal(value, label):
    text = str(value)
    message = f'{label}: ingresa un decimal finito mayor a cero.'
    # Use the same text bound as the persisted reference fields in MariaDB.
    if len(text) > 1000:
        raise ValueError(message)
    try:
        number = Decimal(text)
    except DecimalException:
        raise ValueError(message) from None
    if not number.is_finite() or number <= 0:
        raise ValueError(message)
    return number


def normalize_unit_price(price_clp, package_quantity, package_unit, target_unit):
    """Normaliza un precio referencial de envase a la unidad técnica del recurso."""
    price = positive_reference_decimal(price_clp, 'Precio publicado')
    qty = positive_reference_decimal(package_quantity, 'Cantidad de presentación')
    factor = reference_unit_factor(str(package_unit).strip(), str(target_unit).strip())
    if factor is None:
        raise ValueError('Conversión de unidad no soportada.')
    try:
        with localcontext(prec=CALCULATION_PRECISION):
            converted_qty = qty * factor
            normalized = (price / converted_qty).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    except DecimalException:
        raise ValueError('El precio de referencia queda fuera del rango de cálculo.') from None
    if normalized.is_zero():
        raise ValueError('El precio de referencia queda fuera del rango de cálculo al redondear a cuatro decimales.')
    return normalized


class PriceHistoryStore:
    """Historial local de precios referenciales; nunca altera maestros ni emitidos."""

    def __init__(self, db_path):
        self.db = sqlite3.connect(str(db_path))
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.execute(
                '''CREATE TABLE IF NOT EXISTS reference_price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_code TEXT NOT NULL,
                    source TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    sku_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    package_quantity TEXT NOT NULL,
                    package_unit TEXT NOT NULL,
                    target_unit TEXT NOT NULL,
                    price_clp INTEGER NOT NULL,
                    normalized_unit_price TEXT NOT NULL,
                    observed_at TEXT NOT NULL
                )'''
            )

    def close(self):
        self.db.close()

    def record(self, *, resource_code, source, product_id, sku_id, url,
               package_quantity, package_unit, target_unit, price_clp, observed_at=None):
        validate_url(url)
        normalized = normalize_unit_price(price_clp, package_quantity, package_unit, target_unit)
        stamp = observed_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
        with self.db:
            self.db.execute(
                '''INSERT INTO reference_price_history(
                    resource_code, source, product_id, sku_id, url,
                    package_quantity, package_unit, target_unit,
                    price_clp, normalized_unit_price, observed_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                (str(resource_code), str(source), str(product_id), str(sku_id), url,
                 str(package_quantity), str(package_unit), str(target_unit),
                 int(price_clp), str(normalized), stamp),
            )
        return normalized

    def history(self, resource_code):
        rows = self.db.execute(
            'SELECT * FROM reference_price_history WHERE resource_code=? ORDER BY observed_at DESC, id DESC',
            (str(resource_code),),
        ).fetchall()
        return [dict(r) for r in rows]


def evaluate_price_impact(store, resource_id, candidate_unit_price):
    """Evalúa impacto en APU y presupuestos en elaboración sin tocar emitidos."""
    store.guard('business')
    resource = store.db.execute('SELECT * FROM resources WHERE id=?', (resource_id,)).fetchone()
    if not resource:
        raise ValueError('Recurso no encontrado.')
    current_price = Decimal(resource['price'])
    candidate = positive_reference_decimal(candidate_unit_price, 'Precio referencial')
    try:
        delta = decimal_sum((candidate, current_price.copy_negate()))
    except DecimalException:
        raise ValueError('El precio de referencia queda fuera del rango de cálculo.') from None
    affected_apus = [
        dict(r) for r in store.db.execute(
            'SELECT a.id, a.code, a.name, c.consumption FROM apu_components c '
            'JOIN apu_catalog a ON a.id=c.apu_id WHERE c.resource_id=? ORDER BY a.id',
            (resource_id,),
        ).fetchall()
    ]
    apu_ids = [a['id'] for a in affected_apus]
    affected_draft_budgets = []
    # Drafts are commercial records. Terreno can still see catalog cost and APUs.
    if apu_ids and store.role() != 'Jefe de Terreno':
        placeholders = ','.join('?' for _ in apu_ids)
        drafts = store.db.execute(
            f'''SELECT DISTINCT b.id, b.code, b.project
                FROM budgets b
                JOIN budget_lines l ON l.budget_id=b.id
                JOIN item_apus ia ON ia.item_id=l.item_id
                WHERE b.status='En elaboración' AND ia.apu_id IN ({placeholders})
                ORDER BY b.id''',
            apu_ids,
        ).fetchall()
        affected_draft_budgets = [dict(d) for d in drafts]
    return {
        'resource_id': resource_id,
        'resource_code': resource['code'],
        'current_master_price': current_price,
        'candidate_unit_price': candidate,
        'delta': delta,
        'affected_apus': affected_apus,
        'affected_draft_budgets': affected_draft_budgets,
        'issued_budgets_modified': 0,
    }

def validate_url(url):
    if not isinstance(url, str) or len(url) > 1000:
        raise ValueError('Fuente de Sodimac no permitida.')
    parsed=urlparse(url)
    if parsed.scheme!='https' or parsed.hostname!='www.sodimac.cl' or parsed.port not in (None,443) or parsed.username or parsed.password:
        raise ValueError('Fuente de Sodimac no permitida.')
    return url

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def read_catalog(url):
    validate_url(url)
    request=Request(url,headers={'User-Agent':'SEFEL-Referencia/1.0 (prototipo academico)','Accept':'text/html'})
    with build_opener(SafeRedirect()).open(request,timeout=20) as response:
        validate_url(response.url)
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('El catálogo supera el límite permitido.')
    match=re.search(r'<script\b[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script\s*>',raw.decode('utf-8'),re.S|re.I)
    if not match:raise ValueError('El catálogo cambió de formato o no permite la consulta. Usa Abrir fuente.')
    products=json.loads(match[1]).get('props',{}).get('pageProps',{}).get('results')
    if not isinstance(products,list):raise ValueError('No se recibió una lista de productos utilizable.')
    return products

def price_of(prices):
    for kind in ['internetPrice','normalPrice']:
        for record in prices:
            value=record.get('price')
            if record.get('type')!=kind or not isinstance(value,list) or not value:continue
            text=str(value[0]).replace('.','').strip()
            if re.fullmatch(r'\d{1,10}',text) and 0<int(text)<=1_000_000_000:return int(text)
    return None

def refresh(snapshot,fetch=read_catalog):
    result=json.loads(json.dumps(snapshot));result['errores']=[]
    cache={};updates=0
    for offer in result.get('ofertas',[]):
        url=offer.get('url_fuente','')
        try:
            if url not in cache:
                try:cache[url]=fetch(validate_url(url))
                except Exception as exc:cache[url]=exc
            products=cache[url]
            if isinstance(products,Exception):raise products
            product=next((p for p in products if str(p.get('productId'))==str(offer.get('producto_id'))
                and str(p.get('skuId'))==str(offer.get('sku_id')) and p.get('sellerId')=='SODIMAC_CHILE'),None)
            if not product:raise ValueError('La presentación exacta no figura en el listado consultado.')
            price=price_of(product.get('prices',[]))
            if price is None:raise ValueError('No se encontró un precio general utilizable.')
            offer['precio_publicado_clp']=price
            offer['consultado_en']=datetime.now(timezone.utc).isoformat(timespec='seconds')
            offer['estado']='precio referencial publicado';updates+=1
        except Exception as exc:
            result['errores'].append({'material':offer.get('material',''),'detalle':str(exc)[:220]})
    if updates:
        result['consultado_en']=datetime.now(timezone.utc).isoformat(timespec='seconds')
        result['estado']='parcial' if result['errores'] else 'completo'
    return result,updates
