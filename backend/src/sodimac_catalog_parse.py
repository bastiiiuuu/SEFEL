"""Parse public Sodimac JSON-LD without changing SEFEL resource prices."""
import html
import json
import re
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit


class _Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.inside = False
        self.parts = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'script' and dict(attrs).get('type', '').lower() == 'application/ld+json':
            self.inside = True
            self.parts = []

    def handle_data(self, data):
        if self.inside:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == 'script' and self.inside:
            self.scripts.append(html.unescape(''.join(self.parts)))
            self.inside = False


def parse_pagination(html_text):
    """Read reported pagination without treating a missing count as complete."""
    match = re.search(r'<script\b[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script\s*>', html_text, re.S | re.I)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))['props']['pageProps']['pagination']
        count, per_page, current = data['count'], data['perPage'], data['currentPage']
        if any(type(value) is not int for value in (count, per_page, current)):
            return None
        if not 0 <= count <= 1_000_000 or not 1 <= per_page <= 500 or not 1 <= current <= 25_000:
            return None
        return {'count': count, 'per_page': per_page, 'page': current,
                'pages': max(1, (count + per_page - 1) // per_page)}
    except (ValueError, KeyError, TypeError):
        return None


def _product_url(value):
    if not isinstance(value, str):
        return None
    try:
        url = urlsplit(value)
        valid = url.scheme == 'https' and url.hostname == 'www.sodimac.cl' and url.port in (None, 443) and not url.username and not url.password
    except ValueError:
        return None
    if not valid:
        return None
    if not re.fullmatch(r'/sodimac-cl/articulo/\d+/[^/]+(?:/\d+)?/?', url.path):
        return None
    return urlunsplit(('https', 'www.sodimac.cl', url.path, '', ''))


def parse_catalog(html_text):
    """Return observed products and their CLP offers, without selecting a sale price."""
    parser = _Scripts()
    parser.feed(html_text)
    products = []
    for script in parser.scripts:
        try:
            root = json.loads(script)
        except (ValueError, TypeError):
            continue
        roots = root if isinstance(root, list) else [root]
        for value in roots:
            if not isinstance(value, dict):
                continue
            entries = [x.get('item') for x in value.get('itemListElement', []) if isinstance(x, dict)] if value.get('@type') == 'ItemList' else [value]
            for item in entries:
                if not isinstance(item, dict) or item.get('@type') != 'Product':
                    continue
                url = _product_url(item.get('url'))
                name = item.get('name')
                if not url or not isinstance(name, str) or not name.strip():
                    continue
                offers = item.get('offers', [])
                if isinstance(offers, dict):
                    offers = [offers]
                prices = []
                for offer in offers if isinstance(offers, list) else []:
                    if not isinstance(offer, dict) or offer.get('priceCurrency') != 'CLP':
                        continue
                    try:
                        price = Decimal(str(offer.get('price')))
                        if price.is_finite() and 0 < price <= 1000000000:
                            text = format(price, 'f')
                            if text not in prices:
                                prices.append(text)
                    except InvalidOperation:
                        continue
                if prices:
                    products.append({'name': name.strip(), 'url': url, 'prices_clp': prices})
    if not products:
        match = re.search(r'<script\b[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script\s*>', html_text, re.S | re.I)
        if match:
            try:
                results = json.loads(match.group(1))['props']['pageProps']['results']
                for item in results if isinstance(results, list) else []:
                    if not isinstance(item, dict):
                        continue
                    url = _product_url(item.get('url'))
                    name = item.get('displayName')
                    if not url or not isinstance(name, str) or not name.strip():
                        continue
                    prices = []
                    for offer in item.get('prices', []):
                        if not isinstance(offer, dict) or offer.get('type') not in ('internetPrice', 'normalPrice'):
                            continue
                        for value in offer.get('price', []):
                            if isinstance(value, str) and re.fullmatch(r'(?:\d{1,3}(?:\.\d{3})+|\d{1,10})', value):
                                amount = str(int(value.replace('.', '')))
                                if 0 < int(amount) <= 1000000000 and amount not in prices:
                                    prices.append(amount)
                    if prices:
                        products.append({'name': name.strip(), 'url': url, 'prices_clp': prices})
            except (ValueError, KeyError, TypeError):
                pass
    # A first page can expose prices in JSON-LD while its verified product/SKU
    # identifiers are only present in the structured results. Join by the
    # canonical URL, never by name or an inferred number from the URL.
    match = re.search(r'<script\b[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script\s*>', html_text, re.S | re.I)
    metadata = {}
    if match:
        try:
            results = json.loads(match.group(1))['props']['pageProps']['results']
            for item in results if isinstance(results, list) else []:
                if not isinstance(item, dict):
                    continue
                url = _product_url(item.get('url'))
                if not url:
                    continue
                fields = {}
                for source, target in (('productId', 'product_id'), ('skuId', 'sku_id')):
                    value = item.get(source)
                    if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,60}', value):
                        fields[target] = value
                metadata[url] = fields
        except (ValueError, KeyError, TypeError):
            pass
    unique = {item['url']: item for item in products}
    for url, item in unique.items():
        item.update(metadata.get(url, {}))
    return list(unique.values())
