import json
import tempfile
import unittest
from pathlib import Path
from core import Store,PROJECT_STATES
from demo_data import populate
from sodimac_reference import refresh,validate_url,price_of,SafeRedirect

class DemoReferenceTests(unittest.TestCase):
    def test_population_idempotent_and_four_states(self):
        with tempfile.TemporaryDirectory() as td:
            s=Store(Path(td)/'test.sqlite3');s.actor='test'
            s.db.execute("INSERT INTO users(name,salt,digest,iterations) VALUES('test',x'00',x'00',1000)");s.db.commit()
            try:
                counts=populate(s);self.assertEqual(counts['resources'],36)
                self.assertEqual(counts,populate(s))
                self.assertEqual({p['state'] for p in s.projects()},set(PROJECT_STATES))
                self.assertTrue(all(len(s.lines(b['id']))>=2 for b in s.budgets()))
            finally:s.close()

    def snapshot(self):
        return {'consultado_en':'2026-01-01','ofertas':[{'url_fuente':'https://www.sodimac.cl/lista',
          'producto_id':'1','sku_id':'2','precio_publicado_clp':100,'consultado_en':'2026-01-01'}]}

    def test_failure_preserves_original_date_and_price(self):
        old=self.snapshot()
        def failed(url):raise OSError('sin conexión')
        result,count=refresh(old,failed)
        self.assertEqual(count,0);self.assertEqual(result['ofertas'],old['ofertas'])
        self.assertEqual(result['consultado_en'],old['consultado_en'])

    def test_exact_seller_and_product(self):
        def fake(url):return [{'productId':'1','skuId':'2','sellerId':'SODIMAC_CHILE','prices':[{'type':'internetPrice','price':['2.590']}]}]
        old=self.snapshot();result,count=refresh(old,fake)
        self.assertEqual(count,1);self.assertEqual(result['ofertas'][0]['precio_publicado_clp'],2590)
        self.assertEqual(old['ofertas'][0]['precio_publicado_clp'],100)
        def other(url):return [{'productId':'1','skuId':'2','sellerId':'OTHER','prices':[]}]
        self.assertEqual(refresh(old,other)[1],0)

    def test_external_sources_rejected(self):
        for url in ['http://www.sodimac.cl','https://evil.test','https://www.sodimac.cl.evil.test','https://user@www.sodimac.cl','https://www.sodimac.cl:9999']:
            with self.subTest(url=url),self.assertRaises(ValueError):validate_url(url)
        with self.assertRaises(ValueError):SafeRedirect().redirect_request(None,None,302,'',{},'https://evil.test')

if __name__=='__main__':unittest.main()
