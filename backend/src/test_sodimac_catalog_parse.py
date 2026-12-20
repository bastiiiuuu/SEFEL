import html
import json
import unittest
import tempfile
from pathlib import Path

from sodimac_catalog_parse import parse_catalog, parse_pagination
from sodimac_catalog_refresh import refresh


class SodimacCatalogParseTests(unittest.TestCase):
    def test_pagination_is_validated_and_unknown_is_not_complete(self):
        def page(info):
            return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({'props': {'pageProps': {'pagination': info}}}) + '</script>'
        self.assertEqual(parse_pagination(page({'count': 101, 'perPage': 48, 'currentPage': 2})), {'count': 101, 'per_page': 48, 'page': 2, 'pages': 3})
        self.assertIsNone(parse_pagination(page({'count': 101, 'perPage': 0, 'currentPage': 1})))
        self.assertIsNone(parse_pagination('<html></html>'))

    def test_listing_preserves_distinct_offers_and_removes_tracking(self):
        product = {'@type': 'Product', 'name': 'Clavos',
                   'url': 'https://www.sodimac.cl/sodimac-cl/articulo/123/clavos/456?exp=so_com',
                   'offers': [{'priceCurrency': 'CLP', 'price': '1200'},
                              {'priceCurrency': 'CLP', 'price': '900'},
                              {'priceCurrency': 'USD', 'price': '2'}]}
        listing = {'@type': 'ItemList', 'itemListElement': [{'item': product}]}
        document = '<script type="application/ld+json">' + html.escape(json.dumps(listing)) + '</script>'
        self.assertEqual(parse_catalog(document), [{'name': 'Clavos', 'url': 'https://www.sodimac.cl/sodimac-cl/articulo/123/clavos/456', 'prices_clp': ['1200', '900']}])

    def test_rejects_external_links_invalid_prices_and_broken_data(self):
        listing = {'@type': 'ItemList', 'itemListElement': [
            {'item': {'@type': 'Product', 'name': 'X', 'url': 'https://evil.example/sodimac-cl/articulo/1/x', 'offers': [{'priceCurrency': 'CLP', 'price': '1'}]}},
            {'item': {'@type': 'Product', 'name': 'Y', 'url': 'https://www.sodimac.cl/sodimac-cl/articulo/1/y', 'offers': [{'priceCurrency': 'CLP', 'price': 'NaN'}]}},
        ]}
        document = '<script type="application/ld+json">{bad</script><script type="application/ld+json">' + json.dumps(listing) + '</script>'
        self.assertEqual(parse_catalog(document), [])

    def test_later_page_extracts_internet_and_normal_prices_only(self):
        payload = {'props': {'pageProps': {'results': [{'displayName': 'Cemento 25 kg',
            'url': 'https://www.sodimac.cl/sodimac-cl/articulo/123/cemento',
            'prices': [{'type': 'internetPrice', 'price': ['5.990']},
                       {'type': 'normalPrice', 'price': ['6.990']},
                       {'type': 'cmrPrice', 'price': ['3.990']}]}]}}}
        page = '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(payload) + '</script>'
        self.assertEqual(parse_catalog(page)[0]['prices_clp'], ['5990', '6990'])

    def test_first_page_matches_sku_by_canonical_url(self):
        url = 'https://www.sodimac.cl/sodimac-cl/articulo/123/cemento'
        product = {'@type': 'Product', 'name': 'Cemento', 'url': url, 'offers': [{'priceCurrency': 'CLP', 'price': '5990'}]}
        results = [{'url': url + '?tracking=1', 'productId': '123', 'skuId': '456'},
                   {'url': 'https://evil.example/sodimac-cl/articulo/123/cemento', 'skuId': 'wrong'}]
        page = '<script type="application/ld+json">' + json.dumps(product) + '</script>' + '<script id="__NEXT_DATA__">' + json.dumps({'props': {'pageProps': {'results': results}}}) + '</script>'
        self.assertEqual(parse_catalog(page)[0]['sku_id'], '456')
        self.assertEqual(parse_catalog(page)[0]['product_id'], '123')

    def test_refresh_preserves_cache_when_source_fails_or_disallows(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / 'catalog.json'
            cache.write_text('catálogo anterior', encoding='utf-8')
            with self.assertRaises(PermissionError):
                refresh(cache, fetcher=lambda url, limit: 'User-agent: *\nDisallow: /')
            self.assertEqual(cache.read_text(encoding='utf-8'), 'catálogo anterior')
            with self.assertRaises(ValueError):
                refresh(cache, fetcher=lambda url, limit: 'User-agent: *\nAllow: /' if url.endswith('/robots.txt') else '<html></html>')
            self.assertEqual(cache.read_text(encoding='utf-8'), 'catálogo anterior')

    def test_refresh_persists_a_bounded_observed_catalog(self):
        product = {'@type': 'Product', 'name': 'Clavos',
                   'url': 'https://www.sodimac.cl/sodimac-cl/articulo/123/clavos',
                   'offers': [{'priceCurrency': 'CLP', 'price': '1200'}]}
        page = '<script type="application/ld+json">' + json.dumps(product) + '</script>'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'catalog.json'
            result = refresh(path, fetcher=lambda url, limit: 'User-agent: *\nAllow: /' if url.endswith('/robots.txt') else page)
            self.assertEqual(result['coverage'], 'muestra_parcial')
            self.assertEqual(result['pages_per_category'], 3)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), result)
            self.assertEqual(result['products'][0]['prices_clp'], ['1200'])
