"""Consulta acotada del catálogo público; nunca escribe costos del negocio."""
import json
import re
from datetime import datetime,timezone
from urllib.parse import urlparse
from urllib.request import Request,build_opener,HTTPRedirectHandler

MAX_BYTES=8_000_000

def validate_url(url):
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
