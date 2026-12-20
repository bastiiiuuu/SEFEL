import json
import tempfile
import unittest
from pathlib import Path

from sodimac_catalog_index import search, start_new_cycle, update_batch


def listing(number):
    product = {'displayName': f'Producto {number}', 'skuId': f'SKU-{number}',
               'url': f'https://www.sodimac.cl/sodimac-cl/articulo/{number}/producto',
               'prices': [{'type': 'internetPrice', 'price': [str(number * 1000)]}]}
    payload = {'props': {'pageProps': {'pagination': {'count': 3, 'perPage': 1, 'currentPage': number}, 'results': [product]}}}
    return '<script id="__NEXT_DATA__">' + json.dumps(payload) + '</script>'


class IndexTests(unittest.TestCase):
    def test_interrupted_batch_resumes_and_keeps_products(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'catalog.sqlite'
            calls = []
            def source(url, _limit):
                if url.endswith('/robots.txt'):
                    return 'User-agent: *\nAllow: /'
                page = int(url.rsplit('=', 1)[1]) if '?page=' in url else 1
                calls.append(page)
                if page == 2 and calls.count(2) == 1:
                    raise ValueError('fuente no disponible')
                return listing(page)
            with self.assertRaises(ValueError):
                update_batch(path, categories=('construccion',), fetcher=source, pause=lambda _: None)
            self.assertEqual(search(path)['total'], 1)
            result = update_batch(path, categories=('construccion',), fetcher=source, pause=lambda _: None)
            self.assertTrue(result['finished'])
            self.assertEqual(calls, [1, 2, 2, 3])
            self.assertEqual(search(path)['total'], 3)
            self.assertEqual(search(path, 'SKU-2')['products'][0]['name'], 'Producto 2')
            self.assertEqual(len(search(path, limit=2)['products']), 2)
            start_new_cycle(path)
            self.assertEqual(search(path)['total'], 3)
            update_batch(path, categories=('construccion',), fetcher=source, max_requests=1, pause=lambda _: None)
            self.assertEqual(calls[-1], 1)

    def test_wrong_page_or_disallowed_page_is_not_committed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'catalog.sqlite'
            def wrong(url, _limit):
                return 'User-agent: *\nAllow: /' if url.endswith('/robots.txt') else listing(2)
            with self.assertRaises(ValueError):
                update_batch(path, categories=('construccion',), fetcher=wrong, pause=lambda _: None)
            self.assertEqual(search(path)['total'], 0)
            with self.assertRaises(PermissionError):
                update_batch(path, categories=('construccion',), fetcher=lambda url, limit: 'User-agent: *\nDisallow: /')
            self.assertEqual(search(path)['total'], 0)


if __name__ == '__main__':
    unittest.main()
