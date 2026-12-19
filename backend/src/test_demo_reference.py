import json
import os
import secrets
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app
from core import Store,PROJECT_STATES
from wire import decode
from demo_data import populate
from sodimac_reference import (
    ControlledSampleSource,
    PriceHistoryStore,
    SafeRedirect,
    evaluate_price_impact,
    normalize_unit_price,
    price_of,
    refresh,
    validate_url,
)

class DemoReferenceTests(unittest.TestCase):
    def test_population_idempotent_and_four_states(self):
        with tempfile.TemporaryDirectory() as td:
            s=Store(Path(td)/'test.sqlite3');s.actor='test'
            s.db.execute("INSERT INTO users(name,salt,digest,iterations) VALUES('test',x'00',x'00',1000)");s.db.commit()
            with s.db:s.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'test')")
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

    def test_normalization_requires_a_positive_price_at_catalogue_precision(self):
        self.assertEqual(normalize_unit_price(1, '20000', 'kg', 'kg'), Decimal('0.0001'))
        with self.assertRaisesRegex(ValueError, 'fuera del rango'):
            normalize_unit_price(1, '20001', 'kg', 'kg')

    def test_controlled_sample_normalization_history_and_impact_preserves_issued(self):
        url = 'https://www.sodimac.cl/sodimac-cl/lista/CATG10753/Materiales-de-Obra-Gruesa'
        sample = ControlledSampleSource({
            url: [{'productId': '110276936', 'skuId': '110276939', 'sellerId': 'SODIMAC_CHILE',
                   'prices': [{'type': 'internetPrice', 'price': ['2.590']}]}]
        })
        snap = {
            'consultado_en': '2026-01-01',
            'ofertas': [{'url_fuente': url, 'producto_id': '110276936', 'sku_id': '110276939',
                         'precio_publicado_clp': 2000, 'consultado_en': '2026-01-01'}],
        }
        updated, count = refresh(snap, fetch=sample.fetch)
        self.assertEqual(count, 1)
        self.assertEqual(updated['ofertas'][0]['precio_publicado_clp'], 2590)

        # Normalización de saco 25 kg -> kg
        unit_price = normalize_unit_price(2590, 25, 'kg', 'kg')
        self.assertEqual(unit_price, Decimal('103.6000'))
        with self.assertRaises(ValueError):
            normalize_unit_price(2590, 0, 'kg', 'kg')
        with self.assertRaises(ValueError):
            normalize_unit_price(2590, 25, 'l', 'kg')

        with tempfile.TemporaryDirectory() as td:
            hist = PriceHistoryStore(Path(td) / 'history.sqlite3')
            try:
                hist.record(resource_code='REC-001', source='sodimac', product_id='110276936',
                            sku_id='110276939', url=url, package_quantity=25, package_unit='kg',
                            target_unit='kg', price_clp=2400, observed_at='2026-11-01T10:00:00+00:00')
                hist.record(resource_code='REC-001', source='sodimac', product_id='110276936',
                            sku_id='110276939', url=url, package_quantity=25, package_unit='kg',
                            target_unit='kg', price_clp=2590, observed_at='2026-12-01T10:00:00+00:00')
                rows = hist.history('REC-001')
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]['price_clp'], 2590)
                self.assertEqual(rows[1]['price_clp'], 2400)
            finally:
                hist.close()

            s = Store(Path(td) / 'biz.sqlite3')
            try:
                s.db.execute("INSERT INTO users(name,salt,digest,iterations,role) VALUES('owner',x'00',x'00',1000,'Cargo Mayor')")
                s.db.commit()
                s.actor = 'owner'
                rid = s.save_resource('REC-001', 'Arena gruesa', 'Material', 'kg', '90')
                iid = s.save_item('PAR-001', 'Radier', 'Radier prueba', 'm²', create_apu=False)
                aid = s.save_apu('APU-001', 'APU Radier', 'm²')
                s.set_apu_component(aid, rid, '10')
                s.link_apu(iid, aid, '1')
                bid_issued = s.save_budget('PRE-E', '2026-11-01', 'Emitido', 'Cliente')
                s.add_line(bid_issued, iid, '2')
                s.issue(bid_issued)
                issued_total_before = s.total(bid_issued)
                bid_draft = s.save_budget('PRE-B', '2026-12-01', 'Borrador', 'Cliente')
                s.add_line(bid_draft, iid, '2')

                impact = evaluate_price_impact(s, rid, unit_price)
                self.assertEqual(impact['delta'], Decimal('13.6000'))
                self.assertEqual(len(impact['affected_apus']), 1)
                self.assertEqual([b['code'] for b in impact['affected_draft_budgets']], ['PRE-B'])
                self.assertEqual(impact['issued_budgets_modified'], 0)
                self.assertEqual(s.total(bid_issued), issued_total_before)
            finally:
                s.close()

    def test_api_price_reference_and_impact_endpoints(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / 'api-ref.sqlite3'
            state_path = root / 'sessions.sqlite3'
            s = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    s.create_admin('mayor', 'clave-ficticia-mayor-2026')
                    s.login('mayor', 'clave-ficticia-mayor-2026')
                    rid = s.save_resource('REC-API', 'Arena', 'Material', 'kg', '90')
                    s.db.execute(
                        "INSERT INTO users(name,salt,digest,iterations,role) "
                        "SELECT 'terreno',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='mayor'"
                    )
                    s.db.commit()
            finally:
                s.close()
            self._run_api_price_reference_flow(lambda: Store(db_path), db_path, state_path, rid)

    def _run_api_price_reference_flow(self, store_factory, db_path, state_path, rid):
        store = store_factory()
        try:
            store.login('mayor', 'clave-ficticia-mayor-2026')
            grams = store.save_resource(None, 'Ensayo por gramo', 'Material', 'g', '90')
            cubic = store.save_resource(None, 'Ensayo de catálogo CSV', 'Material', 'm3', '90')
            iid = store.save_item(None, 'Partida de ensayo', 'Fixture de alcance', 'm²')
            store.set_component(iid, rid, '1')
            bid = store.save_budget(None, '2026-12-03', 'Presupuesto ficticio')
            store.add_line(bid, iid, '1')
        finally:
            store.close()
        app = create_app(db_path, state_path, store_factory=store_factory, trusted_hosts=('testserver',))
        with TestClient(app) as client:
            mayor = {'Authorization': 'Bearer ' + client.post('/v1/login', json={'name': 'mayor', 'password': 'clave-ficticia-mayor-2026'}).json()['token']}
            terreno = {'Authorization': 'Bearer ' + client.post('/v1/login', json={'name': 'terreno', 'password': 'clave-ficticia-mayor-2026'}).json()['token']}
            url = 'https://www.sodimac.cl/sodimac-cl/lista/CATG10753/Materiales-de-Obra-Gruesa'
            rev = client.post('/v1/call', headers=mayor, json={'method': 'revision'}).headers['X-SEFEL-Revision']

            # Jefe de Terreno no puede registrar referencias (catalog)
            self.assertEqual(
                client.post('/v1/call', headers={**terreno, 'If-Match': rev},
                            json={'method': 'record_price_reference',
                                  'args': [rid, 'sodimac', '110276936', '110276939', url, '25', 'kg', 2590]}).status_code,
                403,
            )
            # URL externa no permitida -> 422
            self.assertEqual(
                client.post('/v1/call', headers={**mayor, 'If-Match': rev},
                            json={'method': 'record_price_reference',
                                  'args': [rid, 'sodimac', '110276936', '110276939', 'https://evil.test/x', '25', 'kg', 2590]}).status_code,
                422,
            )
            for quantity in ('NaN', 'Infinity', 'texto', '0', '4E-200', '0' * 1100 + '1', '60000000'):
                with self.subTest(quantity=quantity[:16]):
                    response = client.post('/v1/call', headers={**mayor, 'If-Match': rev},
                                           json={'method': 'record_price_reference',
                                                 'args': [rid, 'sodimac', '110276936', '110276939', url, quantity, 'kg', 2590]})
                    self.assertEqual(response.status_code, 422)
            for candidate in ('NaN', 'Infinity', 'texto', '0'):
                with self.subTest(candidate=candidate):
                    response = client.post('/v1/call', headers=mayor,
                                           json={'method': 'evaluate_price_impact', 'args': [rid, candidate]})
                    self.assertEqual(response.status_code, 422)
            refs = client.post('/v1/call', headers=mayor, json={'method': 'price_references', 'args': [rid]})
            self.assertEqual(refs.json(), [])
            self.assertEqual(refs.headers['X-SEFEL-Revision'], rev)
            created = client.post(
                '/v1/call',
                headers={**mayor, 'If-Match': rev},
                json={'method': 'record_price_reference',
                      'args': [rid, 'sodimac', '110276936', '110276939', url, '25', 'kg', 2590]},
            )
            self.assertEqual(created.status_code, 200, created.text)
            self.assertEqual(decode(created.json())['normalized_unit_price'], Decimal('103.6000'))

            refs = client.post('/v1/call', headers=terreno, json={'method': 'price_references', 'args': [rid]})
            self.assertEqual(refs.status_code, 200, refs.text)
            self.assertEqual(len(refs.json()), 1)
            self.assertEqual(refs.json()[0]['sku_id'], '110276939')

            search = client.post('/v1/call', headers=terreno,
                                 json={'method': 'search_sodimac_references', 'args': ['110276939']})
            self.assertEqual(search.status_code, 200, search.text)
            self.assertEqual(search.json()['live_status'], 'not_configured')
            self.assertEqual(search.json()['references'][0]['id'], refs.json()[0]['id'])
            absent = client.post('/v1/call', headers=terreno,
                                 json={'method': 'search_sodimac_references', 'args': ['unknown-sku']})
            self.assertEqual(absent.json(), {'mode': 'manual', 'live_status': 'not_configured', 'references': []})

            impact = client.post('/v1/call', headers=terreno, json={'method': 'evaluate_price_impact', 'args': [rid, '103.6000']})
            self.assertEqual(impact.status_code, 200, impact.text)
            payload = decode(impact.json())
            self.assertEqual(payload['delta'], Decimal('13.6000'))
            self.assertEqual(len(payload['affected_apus']), 1)
            self.assertEqual(payload['affected_draft_budgets'], [])
            self.assertEqual(payload['issued_budgets_modified'], 0)
            commercial = client.post('/v1/call', headers=mayor,
                                     json={'method': 'evaluate_price_impact', 'args': [rid, '103.6000']})
            self.assertEqual(commercial.status_code, 200)
            self.assertEqual([row['id'] for row in commercial.json()['affected_draft_budgets']], [bid])

            for resource, package_unit, target_unit in ((grams, 'g', 'g'), (cubic, 'm³', 'm3')):
                with self.subTest(unit=target_unit):
                    revision = client.post('/v1/call', headers=mayor,
                                           json={'method': 'revision'}).headers['X-SEFEL-Revision']
                    registered = client.post(
                        '/v1/call',
                        headers={**mayor, 'If-Match': revision},
                        json={'method': 'record_price_reference',
                              'args': [resource, 'sodimac', '110276936', '110276939', url, '25', package_unit, 2590]},
                    )
                    self.assertEqual(registered.status_code, 200, registered.text)
                    self.assertEqual(decode(registered.json())['normalized_unit_price'], Decimal('103.6000'))
                    history = client.post('/v1/call', headers=mayor,
                                          json={'method': 'price_references', 'args': [resource]}).json()
                    self.assertEqual([(row['package_unit'], row['target_unit']) for row in history],
                                     [(package_unit, target_unit)])
                    comparison = client.post('/v1/call', headers=mayor,
                                             json={'method': 'evaluate_price_impact', 'args': [resource, '103.6000']})
                    self.assertEqual(decode(comparison.json())['current_master_price'], Decimal('90'))


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaDemoReferenceTests(DemoReferenceTests):
    def test_api_price_reference_and_impact_endpoints(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_ref_' + token
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()

        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'ref', token)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / 'source.sqlite3'
            state_path = root / 'sessions.sqlite3'
            s = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    s.create_admin('mayor', 'clave-ficticia-mayor-2026')
                    s.login('mayor', 'clave-ficticia-mayor-2026')
                    rid = s.save_resource('REC-MARIA', 'Arena Maria', 'Material', 'kg', '90')
                    s.db.execute(
                        "INSERT INTO users(name,salt,digest,iterations,role) "
                        "SELECT 'terreno',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='mayor'"
                    )
                    s.db.commit()
            finally:
                s.close()
            migrate(db_path, config, root / 'migration.json')
            self._run_api_price_reference_flow(lambda: MariaStore(config, root / 'cache'), db_path, state_path, rid)

if __name__=='__main__':unittest.main()
