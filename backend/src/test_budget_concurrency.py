"""Budget edit preconditions, including reads unrelated to the open form."""
import json
import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfReader
from api_server import create_app
from core import Store
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate
from wire import decode


class BudgetConcurrencyCases:
    maria = False

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        database = self.root / 'source.sqlite3'
        password = secrets.token_urlsafe(24)
        store = Store(database)
        try:
            with patch('core.ITERATIONS', 1000):
                store.create_admin('test_editor', password)
            store.login('test_editor', password)
            with store.db:
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'test_editor')")
            self.bid = store.save_budget('', '2026-11-28', 'Original', 'Cliente ficticio')
        finally:
            store.close()
        factory = None
        if self.maria:
            import pymysql
            config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
            self.assertEqual(config.get('host'), '127.0.0.1')
            self.assertTrue(config['database'].startswith('sefel_test_'))
            token = secrets.token_hex(8)
            config['database'] = 'sefel_test_concurrency_' + token
            connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'], password=config['password'], autocommit=True)
            try:
                with connection.cursor() as cursor:
                    cursor.execute('CREATE DATABASE `' + config['database'] + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
            finally:
                connection.close()
            from test_database_cleanup import drop_created_database
            self.addCleanup(drop_created_database, config.copy(), 'concurrency', token)
            migrate(database, config, self.root / 'migration.json')
            factory = lambda: MariaStore(config, self.root / 'cache')
        # Separate application instances share storage, not an in-process lock.
        self.clients = []
        self.headers = []
        for _ in range(2):
            app = create_app(database, self.root / 'sessions.sqlite3', store_factory=factory, trusted_hosts=('testserver',), automatic_codes=True)
            client = TestClient(app)
            self.addCleanup(client.close)
            self.clients.append(client)
            response = client.post('/v1/login', json={'name': 'test_editor', 'password': password})
            self.assertEqual(response.status_code, 200)
            self.headers.append({'Authorization': 'Bearer ' + response.json()['token']})

    def read(self, index, method='budget'):
        response = self.clients[index].post('/v1/call', headers=self.headers[index], json={'method': method, 'args': [self.bid] if method == 'budget' else []})
        self.assertEqual(response.status_code, 200)
        return response

    def save(self, index, data, revision):
        return self.clients[index].post('/v1/call', headers={**self.headers[index], 'If-Match': revision}, json={'method': 'save_budget', 'args': [data['code'], data['date'], data['project'], data['client'], self.bid]})

    def test_sale_pricing_rejects_cross_client_stale_writes(self):
        def call(index, method, args, revision=None):
            headers = self.headers[index].copy()
            if revision is not None:
                headers['If-Match'] = revision
            return self.clients[index].post('/v1/call', headers=headers, json={'method': method, 'args': args})

        first, second = [call(index, 'budget_sale_pricing', [self.bid]) for index in (0, 1)]
        self.assertEqual(first.status_code, 200, first.text)
        revision = first.headers['X-SEFEL-Budget-Revision']
        self.assertEqual(revision, second.headers['X-SEFEL-Budget-Revision'])
        for invalid in (True, 0, 2**63):
            self.assertEqual(call(0, 'budget_sale_pricing', [invalid]).status_code, 422)
            self.assertEqual(call(0, 'set_budget_sale_pricing', [invalid, None, '20.00'], revision).status_code, 409)
        self.assertEqual(call(0, 'set_budget_sale_pricing', [self.bid, '119.00', '20.00'],
                              first.headers['X-SEFEL-Revision']).status_code, 409)
        saved = call(0, 'set_budget_sale_pricing', [self.bid, '119.00', '20.00'], revision)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json(), {'direct_cost': '0.00', 'overhead': '20.00', 'profit': '80.00',
                                        'net': '100.00', 'vat': '19.00', 'gross_total': '119.00',
                                        'vat_rate': '0.19', 'gross_override': '119.00'})
        self.assertEqual(call(1, 'set_budget_sale_pricing', [self.bid, None, '20.00'], revision).status_code, 409)
        fresh = call(1, 'budget_sale_pricing', [self.bid])
        reset = call(1, 'set_budget_sale_pricing', [self.bid, None, '20.00'], fresh.headers['X-SEFEL-Budget-Revision'])
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertEqual((reset.json()['gross_override'], reset.json()['gross_total']), (None, '23.80'))

    def test_unrelated_read_does_not_authorize_stale_form(self):
        opened = self.read(1)
        first = self.read(0)
        self.assertEqual(self.save(0, {**first.json(), 'project': 'Cambio A'}, first.headers['X-SEFEL-Revision']).status_code, 200)
        refreshed = self.read(1, 'resources')
        self.assertNotEqual(refreshed.headers['X-SEFEL-Revision'], opened.headers['X-SEFEL-Revision'])
        # The form must retain the revision received with its own data.
        rejected = self.save(1, {**opened.json(), 'client': 'Cambio B'}, opened.headers['X-SEFEL-Revision'])
        self.assertEqual(rejected.status_code, 409)
        final = self.read(1).json()
        self.assertEqual(final['project'], 'Cambio A')
        self.assertEqual(final['client'], 'Cliente ficticio')

    def test_retry_keeps_precondition_until_explicit_reload(self):
        opened = self.read(1)
        self.assertEqual(self.save(0, {**opened.json(), 'project': 'Cambio A'}, opened.headers['X-SEFEL-Revision']).status_code, 200)
        for _ in range(2):
            self.assertEqual(self.save(1, opened.json(), opened.headers['X-SEFEL-Revision']).status_code, 409)
        fresh = self.read(1)
        self.assertEqual(self.save(1, {**fresh.json(), 'client': 'Cambio B'}, fresh.headers['X-SEFEL-Revision']).status_code, 200)
        self.assertEqual(self.read(0).json()['project'], 'Cambio A')


    def rpc(self, index, method, args, revision):
        return self.clients[index].post('/v1/call',
            headers={**self.headers[index], 'If-Match': revision},
            json={'method': method, 'args': args})

    def write_current(self, method, **kwargs):
        revision = self.read(0).headers['X-SEFEL-Revision']
        return self.clients[0].post('/v1/call',
            headers={**self.headers[0], 'If-Match': revision},
            json={'method': method, 'kwargs': kwargs})

    def classify_budget_costs(self, bid):
        response = self.rpc(0, 'budget_tax_components', [bid], '0')
        self.assertEqual(response.status_code, 200, response.text)
        for component in response.json():
            current = self.rpc(0, 'budget_tax_components', [bid], '0')
            revision = current.headers['X-SEFEL-Budget-Revision']
            result = self.rpc(0, 'set_budget_component_tax', [bid, component['id'], 'full_cost'], revision)
            self.assertEqual(result.status_code, 200, result.text)

    def test_duplicate_budget_reprices_atomically_and_preserves_original(self):
        def write(method, **kwargs):
            response = self.write_current(method, **kwargs)
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        def create_line(name, price, quantity):
            rid = write('save_resource', code=None, name=name, category='Material', unit='un', price=price)
            iid = write('save_item', code=None, name=name, description='Ensayo', unit='un')
            write('set_component', iid=iid, rid=rid, consumption='1')
            write('add_line', bid=self.bid, iid=iid, quantity=quantity)
            return rid, iid

        rid, _ = create_line('Material de bajo precio', '0.0049', '100')
        _, second = create_line('Segundo material', '1', '1')
        self.classify_budget_costs(self.bid)
        write('issue', bid=self.bid)
        original = self.read(0)
        revision = original.headers['X-SEFEL-Budget-Revision']
        lines = self.rpc(0, 'lines', [self.bid], '0').json()
        pdf = self.rpc(0, 'document_bytes', [self.bid], '0').json()
        resource = next(row for row in self.read(0, 'resources').json() if row['id'] == rid)
        write('save_resource', code=resource['code'], name=resource['name'], category='Material',
              unit='un', price='0.0069', rid=rid)

        prior_global = self.read(0).headers['X-SEFEL-Revision']
        copy_id = write('duplicate_budget', source_bid=self.bid, date='2026-12-03')
        self.assertNotEqual(copy_id, self.bid)
        duplicate = self.rpc(0, 'budget', [copy_id], '0').json()
        self.assertNotEqual(duplicate['code'], original.json()['code'])
        self.assertEqual(duplicate['date'], '2026-12-03')
        self.assertEqual(duplicate['status'], 'En elaboración')
        self.assertIsNone(duplicate['issued_at'])
        duplicate_lines = self.rpc(0, 'lines', [copy_id], '0').json()
        self.assertEqual([line['quantity'] for line in duplicate_lines], ['100', '1'])
        self.assertEqual([line['subtotal'] for line in duplicate_lines], ['0.69', '1.00'])
        self.assertEqual(self.rpc(0, 'document_bytes', [copy_id], '0').status_code, 422)
        self.assertEqual(self.rpc(1, 'duplicate_budget', [self.bid, '2026-12-03'], prior_global).status_code, 409)

        second_item = next(row for row in self.read(0, 'items').json() if row['id'] == second)
        write('save_item', code=second_item['code'], name=second_item['name'],
              description=second_item['description'], unit='un', active=False, iid=second)
        before = self.read(0, 'budgets')
        response = self.write_current('duplicate_budget', source_bid=self.bid, date='2026-12-03')
        self.assertEqual(response.status_code, 422)
        after = self.read(0, 'budgets')
        self.assertEqual(after.json(), before.json())
        self.assertEqual(after.headers['X-SEFEL-Revision'], before.headers['X-SEFEL-Revision'])
        self.assertEqual(self.read(0).json(), original.json())
        self.assertEqual(self.read(0).headers['X-SEFEL-Budget-Revision'], revision)
        self.assertEqual(self.rpc(1, 'lines', [self.bid], '0').json(), lines)
        self.assertEqual(self.rpc(1, 'document_bytes', [self.bid], '0').json(), pdf)

    def test_duplicate_budget_rechecks_the_unit_of_each_historical_quantity(self):
        def write(method, **kwargs):
            response = self.write_current(method, **kwargs)
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        rid = write('save_resource', code=None, name='Material', category='Material', unit='un', price='10')
        for label in ('Primera partida', 'Partida con unidad modificada'):
            iid = write('save_item', code=None, name=label, description='Ensayo', unit='m2')
            write('set_component', iid=iid, rid=rid, consumption='1')
            write('add_line', bid=self.bid, iid=iid, quantity='2')
        self.classify_budget_costs(self.bid)
        write('issue', bid=self.bid)
        original = self.read(0)
        original_lines = self.rpc(0, 'lines', [self.bid], '0').json()
        original_pdf = self.rpc(0, 'document_bytes', [self.bid], '0').json()

        item = next(row for row in self.read(0, 'items').json() if row['id'] == iid)
        apu, = self.rpc(0, 'item_apus', [iid], '0').json()

        def change_unit(unit):
            write('unlink_apu', iid=iid, aid=apu['id'])
            write('save_item', code=item['code'], name=item['name'], description=item['description'], unit=unit, iid=iid)
            write('save_apu', code=apu['code'], name=apu['name'], unit=unit, aid=apu['id'])
            write('link_apu', iid=iid, aid=apu['id'])

        change_unit('m²')
        copy_id = write('duplicate_budget', source_bid=self.bid, date='2026-12-03')
        copy_lines = self.rpc(0, 'lines', [copy_id], '0').json()
        self.assertEqual([(line['unit'], line['quantity']) for line in copy_lines], [('m2', '2'), ('m²', '2')])

        change_unit('m³')
        listed = self.read(0, 'budgets')
        response = self.write_current('duplicate_budget', source_bid=self.bid, date='2026-12-03')
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn('unidad', response.json()['detail'])
        after = self.read(0, 'budgets')
        self.assertEqual(after.json(), listed.json())
        self.assertEqual(after.headers['X-SEFEL-Revision'], listed.headers['X-SEFEL-Revision'])
        self.assertEqual(self.read(0).json(), original.json())
        self.assertEqual(self.rpc(0, 'lines', [self.bid], '0').json(), original_lines)
        self.assertEqual(self.rpc(0, 'document_bytes', [self.bid], '0').json(), original_pdf)

    def test_invalid_catalog_references_do_not_report_success(self):
        created = self.write_current('save_contact', kind='Cliente', code=None, name='Contacto original')
        self.assertEqual(created.status_code, 200, created.text)
        cid = created.json()
        revision = self.read(0).headers['X-SEFEL-Revision']
        wrong_kind = self.write_current('save_contact', kind='Proveedor', code='CLI-000001',
                                        name='No debe cambiar', cid=cid)
        missing_resource = self.write_current('set_supplier', rid=999999, cid=None)
        self.assertEqual(wrong_kind.status_code, 422)
        self.assertEqual(missing_resource.status_code, 422)
        self.assertEqual(self.read(0).headers['X-SEFEL-Revision'], revision)
        self.assertEqual(self.rpc(0, 'contacts', ['Cliente'], '0').json()[0]['name'], 'Contacto original')

    def test_strict_codes_all_five_entities_preserve_existing_codes(self):
        cases = [
            ('save_resource', 'resources', 'rid', dict(name='Acero', category='Material', unit='kg', price='0.49')),
            ('save_item', 'items', 'iid', dict(name='Partida', description='Ensayo', unit='m²')),
            ('save_apu', 'apus', 'aid', dict(name='APU', unit='m²')),
            ('save_budget', 'budgets', 'bid', dict(date='2026-11-28', project='Ensayo')),
            ('save_contact', 'contacts', 'cid', dict(kind='Cliente', name='Cliente ficticio')),
        ]
        for method, listing, identifier, fields in cases:
            for code in (None, ''):
                with self.subTest(method=method, code=code):
                    created = self.write_current(method, code=code, **fields)
                    self.assertEqual(created.status_code, 200, created.text)
                    rows = (self.rpc(0, listing, ['Cliente'], '0') if listing == 'contacts'
                            else self.read(0, listing)).json()
                    row = next(r for r in rows if r['id'] == created.json())
                    self.assertRegex(row['code'], r'^[A-Z]{3}-\d{6,}$')
                    fields_update = {**fields, identifier: row['id']}
                    self.assertEqual(self.write_current(method, code=row['code'], **fields_update).status_code, 200)
                    for invalid in ('MANUAL', '', None):
                        self.assertEqual(self.write_current(method, code=invalid, **fields_update).status_code, 422)
                    self.assertEqual(self.write_current(method, code='MANUAL', **fields).status_code, 422)

    def test_simultaneous_scoped_issue_checks_revision_inside_transaction(self):
        rid = self.write_current('save_resource', code=None, name='Acero', category='Material', unit='kg', price='119').json()
        iid = self.write_current('save_item', code=None, name='Partida', description='Ensayo', unit='m²').json()
        self.assertEqual(self.write_current('set_component', iid=iid, rid=rid, consumption='1').status_code, 200)
        self.assertEqual(self.write_current('add_line', bid=self.bid, iid=iid, quantity='1').status_code, 200)
        self.classify_budget_costs(self.bid)
        revision = self.read(0).headers['X-SEFEL-Budget-Revision']
        barrier = Barrier(2, timeout=10)
        original = Store.issue_classified

        def concurrently(store, bid):
            barrier.wait()
            return original(store, bid)

        def submit(index):
            if self.maria:
                # MariaStore acquires a database-wide advisory lock on entry.
                # Synchronizing inside the store would deadlock the test itself.
                barrier.wait()
            return self.rpc(index, 'issue', [self.bid], revision)

        with ThreadPoolExecutor(max_workers=2) as pool:
            if self.maria:
                responses = list(pool.map(submit, (0, 1)))
            else:
                with patch.object(Store, 'issue_classified', concurrently):
                    responses = list(pool.map(submit, (0, 1)))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409],
                         [response.text for response in responses])
        self.assertEqual(self.read(0).json()['status'], 'Emitido')

    def test_scoped_revision_protects_every_budget_mutation(self):
        rid = self.write_current('save_resource', code=None, name='Acero', category='Material', unit='kg', price='0.49').json()
        iid = self.write_current('save_item', code=None, name='Partida', description='Ensayo', unit='m²').json()
        self.assertEqual(self.write_current('set_component', iid=iid, rid=rid, consumption='1').status_code, 200)
        stale = self.read(0).headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.rpc(0, 'add_line', [self.bid, iid, '100'], stale).status_code, 200)
        line = self.rpc(0, 'lines', [self.bid], '0').json()[0]['id']
        for method, args in [('add_line', [self.bid, iid, '200']), ('remove_line', [self.bid, line]), ('issue', [self.bid])]:
            self.assertEqual(self.rpc(1, method, args, stale).status_code, 409)
        fresh = self.read(0).headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.rpc(0, 'add_line', [self.bid, iid, '200'], fresh).status_code, 200)
        fresh = self.read(0).headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.rpc(0, 'remove_line', [self.bid, line], fresh).status_code, 200)
        fresh = self.read(0).headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.rpc(0, 'add_line', [self.bid, iid, '100'], fresh).status_code, 200)
        self.classify_budget_costs(self.bid)
        fresh = self.read(0).headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.rpc(0, 'issue', [self.bid], fresh).status_code, 200)
        self.assertEqual(self.rpc(1, 'issue', [self.bid], fresh).status_code, 409)

    def test_repeating_delivery_preserves_the_existing_project_and_revision(self):
        def write(method, **kwargs):
            result = self.write_current(method, **kwargs)
            self.assertEqual(result.status_code, 200, result.text)
            return result.json()

        resource = write('save_resource', code=None, name='Acero', category='Material', unit='kg', price='0.49')
        item = write('save_item', code=None, name='Partida', description='Ensayo', unit='m²')
        write('set_component', iid=item, rid=resource, consumption='1')
        write('add_line', bid=self.bid, iid=item, quantity='2')
        self.classify_budget_costs(self.bid)
        write('issue', bid=self.bid)
        write('document_bytes', bid=self.bid)
        opened = self.read(1, 'projects')
        self.assertEqual(opened.json(), [])

        original_revision = opened.headers['X-SEFEL-Revision']
        sent = self.rpc(0, 'mark_sent', [self.bid], original_revision)
        self.assertEqual(sent.status_code, 200, sent.text)
        self.assertEqual(self.rpc(1, 'mark_sent', [self.bid], original_revision).status_code, 409)
        project, = self.read(0, 'projects').json()
        write('advance_project', pid=project['id'], new_state='Proyecto Aprobado')

        refreshed = self.read(1, 'projects')
        self.assertEqual(refreshed.json()[0]['state'], 'Proyecto Aprobado')
        current_revision = refreshed.headers['X-SEFEL-Revision']
        repeated = self.rpc(1, 'mark_sent', [self.bid], current_revision)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json(), sent.json())
        self.assertEqual(repeated.headers['X-SEFEL-Revision'], current_revision)
        self.assertEqual(self.read(0, 'projects').json(), refreshed.json())

    def test_send_base_with_an_additional_revision_in_the_same_project(self):
        def write(method, **kwargs):
            result = self.write_current(method, **kwargs)
            self.assertEqual(result.status_code, 200, result.text)
            return result.json()

        project_id = write('create_project', name='Obra con revisión')
        write('assign_project_budget', pid=project_id, bid=self.bid)
        resource = write('save_resource', code=None, name='Acero', category='Material', unit='kg', price='0.49')
        item = write('save_item', code=None, name='Partida', description='Ensayo', unit='m²')
        write('set_component', iid=item, rid=resource, consumption='1')
        write('add_line', bid=self.bid, iid=item, quantity='2')
        self.classify_budget_costs(self.bid)
        write('issue', bid=self.bid)
        pdf = write('document_bytes', bid=self.bid)
        revision_id = write('create_budget_revision', source_bid=self.bid, date='2026-11-29')
        self.classify_budget_costs(revision_id)
        write('issue', bid=revision_id)
        write('document_bytes', bid=revision_id)
        self.assertEqual(
            write('link_project_budget', pid=project_id, bid=revision_id),
            {'linked': True, 'financial_effect': False},
        )

        before = self.read(0, 'projects')
        self.assertEqual(before.json()[0]['state'], 'En elaboración')
        sent = self.rpc(0, 'mark_sent', [self.bid], before.headers['X-SEFEL-Revision'])
        self.assertEqual(sent.status_code, 200, sent.text)
        after = self.read(0, 'projects')
        project, = after.json()
        self.assertEqual((project['id'], project['budget_id'], project['state']),
                         (project_id, self.bid, 'Enviado a cliente'))
        current_revision = after.headers['X-SEFEL-Revision']
        retry = self.rpc(1, 'mark_sent', [self.bid], current_revision)
        self.assertEqual(retry.status_code, 200, retry.text)
        self.assertEqual(retry.headers['X-SEFEL-Revision'], current_revision)
        self.assertEqual(self.rpc(1, 'mark_sent', [revision_id], current_revision).status_code, 422)
        self.assertEqual(self.rpc(0, 'document_bytes', [self.bid], '0').json(), pdf)
        self.assertEqual(self.read(0, 'projects').json(), after.json())

    def test_resource_search_accepts_empty_category_from_client(self):
        created = self.write_current('save_resource', code=None, name='Acero de ensayo',
                                     category='Material', unit='kg', price='100')
        self.assertEqual(created.status_code, 200, created.text)
        for category in ('', 'Todas', 'Material'):
            result = self.rpc(1, 'resources', ['acero', category], '0')
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual([row['id'] for row in result.json()], [created.json()])
        self.assertEqual(self.rpc(1, 'resources', ['acero', 'Equipo'], '0').json(), [])
        self.assertEqual(self.rpc(1, 'resources', ['ausente', ''], '0').json(), [])

    def test_financial_aggregate_reconciles_states_commitments_and_voids(self):
        from core import CATEGORIES, PROJECT_STATES
        from decimal import Decimal

        def write(method, **kwargs):
            result = self.write_current(method, **kwargs)
            self.assertEqual(result.status_code, 200, result.text)
            return result.json()

        def check(count, spent, committed, has_expenses):
            total = decode(self.read(0, 'active_project_financials').json())
            self.assertEqual(total['active_projects'], count)
            self.assertEqual(total['has_recorded_expenses'], has_expenses)
            self.assertEqual(total['actual'], Decimal(spent))
            self.assertEqual(total['committed'], Decimal(committed))
            sums = dict.fromkeys(('planned', 'actual', 'committed', 'balance', 'available'), Decimal(0))
            for project in self.read(0, 'projects').json():
                if project['state'] in PROJECT_STATES[1:3]:
                    response = self.rpc(0, 'cost_summary', [project['id']], '0')
                    for row in decode(response.json()):
                        for key in sums: sums[key] += row[key]
            for key in sums: self.assertEqual(total[key], sums[key])
            return total

        check(0, '0', '0', False)
        rid = write('save_resource', code=None, name='Acero', category='Material', unit='kg', price='1')
        iid = write('save_item', code=None, name='Partida', description='Ensayo', unit='m²')
        write('set_component', iid=iid, rid=rid, consumption='1')
        write('add_line', bid=self.bid, iid=iid, quantity='1')
        revision = self.read(0).headers['X-SEFEL-Budget-Revision']
        rejected = self.rpc(0, 'set_budget_sale_pricing', [self.bid, '119.00', '5.00'], revision)
        self.assertEqual(rejected.status_code, 422, rejected.text)
        self.assertEqual(self.read(1).headers['X-SEFEL-Budget-Revision'], revision)
        self.classify_budget_costs(self.bid)
        write('issue', bid=self.bid)
        write('document_bytes', bid=self.bid)
        write('mark_sent', bid=self.bid)
        pid = self.read(0, 'projects').json()[0]['id']
        check(0, '0', '0', False)
        write('advance_project', pid=pid, new_state=PROJECT_STATES[1])
        check(1, '0', '0', False)
        write('set_allocations', pid=pid, values=dict.fromkeys(CATEGORIES, '0'))
        self.assertEqual(check(1, '0', '0', False)['planned'], 0)
        cid = write('add_commitment', pid=pid, category='Material', description='Reserva', value='80')
        self.assertEqual(check(1, '0', '80', False)['available'], -80)
        eid = write('add_expense', pid=pid, category='Material', date='2026-11-28', description='Pago', value='30', commitment_id=cid)
        self.assertEqual(check(1, '30', '50', True)['available'], -80)
        write('void_expense', pid=pid, eid=eid, reason='Corrección ficticia')
        check(1, '0', '80', False)
        write('advance_project', pid=pid, new_state=PROJECT_STATES[2])
        write('add_expense', pid=pid, category='Material', date='2026-11-28', description='Pago total', value='80', commitment_id=cid)
        check(1, '80', '0', True)
        expenses = self.rpc(0, 'expenses', [pid], '0').json()
        self.assertEqual(len(expenses), 2)
        self.assertEqual(sum(Decimal(row['amount']) for row in expenses if row['void_reason'] is None), 80)
        self.assertEqual(decode(self.rpc(0, 'commitments', [pid], '0').json())[0]['outstanding'], 0)
        write('advance_project', pid=pid, new_state=PROJECT_STATES[3])
        check(0, '0', '0', False)
        reason = 'Revisión de cierre'.ljust(500, 'x')
        write('advance_project', pid=pid, new_state=PROJECT_STATES[2], reason=reason)
        events = self.read(0, 'security_events').json()
        self.assertTrue(any(event['detail'].endswith(reason) for event in events))
        check(1, '80', '0', True)

    def test_demo_is_disabled_by_default(self):
        revision = self.read(0).headers['X-SEFEL-Revision']
        self.assertEqual(self.rpc(0, 'load_demo', [], revision).status_code, 403)
        self.assertEqual(self.read(0, 'resources').json(), [])

    def test_budget_revision_is_bound_to_the_record(self):
        opened = self.read(0)
        token = opened.headers['X-SEFEL-Budget-Revision']
        created = self.rpc(1, 'save_budget', [None, '2026-11-28', 'Otra obra'],
                           opened.headers['X-SEFEL-Revision'])
        self.assertEqual(created.status_code, 200)
        self.assertEqual(self.save(0, {**opened.json(), 'project': 'Cambio A'}, token).status_code, 200)
        self.assertEqual(self.save(1, opened.json(), token).status_code, 409)
        original = self.read(0)
        other = self.rpc(1, 'budget', [created.json()], '0')
        moved = self.rpc(1, 'save_budget', [other.json()['code'], '2026-11-28', 'Incorrecto', '', created.json()],
                         original.headers['X-SEFEL-Budget-Revision'])
        self.assertEqual(moved.status_code, 409)
        self.assertEqual(self.read(0).json()['project'], 'Cambio A')


class SQLiteBudgetConcurrencyTests(BudgetConcurrencyCases, unittest.TestCase):
    def test_development_accepts_demo_and_requires_automatic_creation_codes(self):
        app = create_app(self.root / 'source.sqlite3', self.root / 'sessions.sqlite3',
                         trusted_hosts=('testserver',), development=True, automatic_codes=True)
        with TestClient(app) as client:
            self.clients[0] = client
            revision = self.read(0).headers['X-SEFEL-Revision']
            manual = ['MANUAL', 'Acero', 'Material', 'kg', '1']
            self.assertEqual(self.rpc(0, 'save_resource', manual, revision).status_code, 422)
            self.assertEqual(self.rpc(0, 'load_demo', [], revision).status_code, 200)
            self.assertTrue(self.read(0, 'resources').json())


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Real-engine config not provided')
class MariaBudgetConcurrencyTests(BudgetConcurrencyCases, unittest.TestCase):
    maria = True

    def test_subcent_cost_rounds_only_after_quantity_in_mariadb(self):
        def write(method, **kwargs):
            response = self.write_current(method, **kwargs)
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        rid = write('save_resource', code=None, name='Acero', category='Material', unit='kg', price='0.0049')
        equipment = write('save_resource', code=None, name='Mezcladora', category='Equipo', unit='h', price='25')
        iid = write('save_item', code=None, name='Partida', description='Ensayo', unit='m²')
        aid = self.read(0, 'apus').json()[0]['id']
        write('set_apu_component', aid=aid, rid=rid, consumption='1.000001')
        write('link_apu', iid=iid, aid=aid, factor='1.000001')
        write('add_line', bid=self.bid, iid=iid, quantity='100')

        resources = self.read(0, 'resources').json()
        self.assertEqual({row['id'] for row in resources}, {rid, equipment})
        filtered = self.rpc(0, 'resources', ['acero', 'Material'], '0')
        self.assertEqual(filtered.status_code, 200, filtered.text)
        steel, = filtered.json()
        self.assertEqual((steel['id'], steel['unit'], steel['price']), (rid, 'kg', '0.0049'))
        item, = self.read(0, 'items').json()
        self.assertEqual((item['id'], item['unit'], item['apu_id'], item['apu_count']), (iid, 'm²', aid, 1))
        breakdown = self.rpc(0, 'apu_breakdown', [aid], '0')
        self.assertEqual(breakdown.status_code, 200, breakdown.text)
        component, = breakdown.json()
        self.assertEqual((component['id'], component['consumption'], component['partial']),
                         (rid, '1.000001', '0.0049000049'))

        detailed = self.rpc(1, 'lines', [self.bid], '0')
        self.assertEqual(detailed.status_code, 200, detailed.text)
        line, = detailed.json()
        self.assertEqual(line['quantity'], '100')
        self.assertEqual(line['unit_price'], '0.0049000098000049')
        self.assertEqual(line['subtotal'], '0.49')
        self.classify_budget_costs(self.bid)
        line, = self.rpc(1, 'lines', [self.bid], '0').json()
        write('issue', bid=self.bid)
        summary, = self.read(1, 'budget_summaries').json()
        self.assertEqual((summary['id'], summary['client'], summary['total']), (self.bid, 'Cliente ficticio', '0.49'))

        document = self.rpc(0, 'document_bytes', [self.bid], '0')
        self.assertEqual(document.status_code, 200, document.text)
        pdf = decode(document.json())
        text = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
        # The customer's unit price reflects the rounded issued line total;
        # the internal exact catalog price is verified separately above.
        self.assertIn('$ 0,0049', text)
        self.assertIn('$ 0,49', text)

        write('save_resource', code=steel['code'], name='Acero', category='Material', unit='kg', price='3.00', rid=rid)
        self.assertEqual(self.rpc(1, 'lines', [self.bid], '0').json()[0], line)
        self.assertEqual(decode(self.rpc(1, 'document_bytes', [self.bid], '0').json()), pdf)

    def simultaneous(self, method, arguments, revision):
        barrier = Barrier(2, timeout=10)

        def submit(index):
            barrier.wait()
            return self.rpc(index, method, arguments[index], revision)

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(submit, range(2)))

    def test_simultaneous_creation_and_retry_do_not_duplicate_codes(self):
        revision = self.read(0).headers['X-SEFEL-Revision']
        arguments = [['', name, 'Material', 'kg', '0.49'] for name in ('Acero A', 'Acero B')]
        responses = self.simultaneous('save_resource', arguments, revision)
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        winner = next(index for index, response in enumerate(responses) if response.status_code == 200)
        self.assertEqual(self.rpc(winner, 'save_resource', arguments[winner], revision).status_code, 409)
        current = self.read(0, 'resources').headers['X-SEFEL-Revision']
        self.assertEqual(self.rpc(1 - winner, 'save_resource', arguments[1 - winner], current).status_code, 200)
        self.assertEqual({r['code'] for r in self.read(0, 'resources').json()}, {'REC-000001', 'REC-000002'})

    def test_simultaneous_issue_and_pdf_recovery(self):
        revision = self.read(0).headers['X-SEFEL-Revision']

        def write(method, *args):
            nonlocal revision
            response = self.rpc(0, method, list(args), revision)
            self.assertEqual(response.status_code, 200, response.text)
            revision = response.headers['X-SEFEL-Revision']
            return response.json()

        resource = write('save_resource', '', 'Acero', 'Material', 'kg', '0.49')
        item = write('save_item', '', 'Partida', 'Partida ficticia', 'm²')
        write('set_component', item, resource, '1.000001')
        apu = self.read(0, 'apus').json()[0]['id']
        write('link_apu', item, apu, '1.000001')
        self.assertEqual(self.rpc(0, 'link_apu', [item, apu, '1.0000001'], revision).status_code, 422)
        self.assertEqual(self.rpc(0, 'add_line', [self.bid, item, '1.00001'], revision).status_code, 422)
        write('add_line', self.bid, item, '10')
        write('add_line', self.bid, item, '100')
        lines = self.rpc(0, 'lines', [self.bid], revision).json()
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]['subtotal'], '49.00')
        catalog = self.read(0, 'resources').json()
        self.assertEqual(catalog[0]['price'], '0.49')
        self.assertEqual(self.read(0, 'items').json()[0]['id'], item)
        breakdown = self.rpc(0, 'apu_breakdown', [apu], revision).json()
        self.assertEqual(breakdown[0]['consumption'], '1.000001')
        self.assertEqual(breakdown[0]['partial'], '0.49000049')
        self.assertEqual(self.rpc(0, 'remove_line', [self.bid, 99999], revision).status_code, 422)
        self.classify_budget_costs(self.bid)
        revision = self.read(0).headers['X-SEFEL-Revision']
        original_execute = Connection.execute

        def fail_issue(connection, query, args=()):
            if query.startswith('INSERT INTO audit(') and 'emitir presupuesto' in args:
                raise OSError('fallo de escritura simulado')
            return original_execute(connection, query, args)

        with patch.object(Connection, 'execute', fail_issue):
            self.assertEqual(self.rpc(0, 'issue', [self.bid], revision).status_code, 500)
        self.assertEqual(self.read(0).json()['status'], 'En elaboración')
        scoped_revision = self.read(0).headers['X-SEFEL-Budget-Revision']
        results = self.simultaneous('issue', [[self.bid], [self.bid]], scoped_revision)
        self.assertEqual(sorted(response.status_code for response in results), [200, 409])
        self.assertEqual(self.read(0).json()['status'], 'Emitido')
        self.assertEqual(self.read(0, 'budget_summaries').json()[0]['total'], '49.00')

        with patch('documents.build_pdf', side_effect=OSError('fallo de generación simulado')):
            self.assertEqual(self.rpc(0, 'document_bytes', [self.bid], revision).status_code, 500)
        original_document_bytes = Store.document_bytes

        def fail_pdf_storage(store, bid, content=None):
            if content is not None:
                raise OSError('fallo de almacenamiento simulado')
            return original_document_bytes(store, bid)

        with patch.object(Store, 'document_bytes', fail_pdf_storage):
            self.assertEqual(self.rpc(0, 'document_bytes', [self.bid], revision).status_code, 500)
        self.assertEqual(self.read(0).json()['status'], 'Emitido')
        results = self.simultaneous('document_bytes', [[self.bid], [self.bid]], revision)
        self.assertTrue(all(response.status_code == 200 for response in results))
        first, second = (decode(response.json()) for response in results)
        self.assertTrue(first.startswith(b'%PDF-'))
        self.assertEqual(first, second)
        revision = self.read(0).headers['X-SEFEL-Revision']
        self.assertEqual(self.read(0, 'active_project_financials').json()['active_projects'], 0)
        sent = self.simultaneous('mark_sent', [[self.bid], [self.bid]], revision)
        self.assertEqual(sorted(response.status_code for response in sent), [200, 409])
        current = self.read(0, 'projects')
        project, = current.json()
        revision = current.headers['X-SEFEL-Revision']
        project = project['id']
        write('advance_project', project, 'Proyecto Aprobado')
        write('add_expense', project, 'Material', '2026-11-28', 'Compra ficticia', '12.49')
        financials = decode(self.read(0, 'active_project_financials').json())
        self.assertEqual(financials['active_projects'], 1)
        self.assertTrue(financials['has_recorded_expenses'])
        self.assertEqual(str(financials['planned']), '49.00')
        self.assertEqual(str(financials['actual']), '12.49')
        self.assertEqual(str(financials['available']), '36.51')
