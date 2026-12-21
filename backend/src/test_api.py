import tempfile
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
from fastapi.testclient import TestClient
from api_server import create_app,state_connection,WRITES
from core import Store, StoreBusyError
from wire import encode,decode


class SessionStateMigrationTests(unittest.TestCase):
    def test_legacy_deadlines_are_bounded_and_preserved_on_restart(self):
        for existing_column in (False, True):
            with self.subTest(existing_absolute_deadline_column=existing_column), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                state = root / 'legacy-sessions.sqlite3'
                business = root / 'business.sqlite3'
                now = 1000000
                if existing_column:
                    with state_connection(state) as db:
                        db.execute('CREATE TABLE sessions(digest TEXT PRIMARY KEY, account TEXT, expires REAL, '
                                   'absolute_expires REAL NOT NULL DEFAULT 0)')
                        db.execute('INSERT INTO sessions VALUES(?,?,?,?)',
                                   ('existing-row', 'fixture', now + 350, now + 500))
                else:
                    with state_connection(state) as db:
                        db.execute('CREATE TABLE sessions(digest TEXT PRIMARY KEY, account TEXT, expires REAL)')
                with state_connection(state) as db:
                    db.executemany('INSERT INTO sessions(digest,account,expires) VALUES(?,?,?)', (
                        ('expired-row', 'fixture', now - 1),
                        ('short-row', 'fixture', now + 200),
                        ('long-row', 'fixture', now + 2500),
                    ))

                expected = {
                    'expired-row': (now - 1, now - 1),
                    'short-row': (now + 200, now + 200),
                    'long-row': (now + 1800, now + 1800),
                }
                if existing_column:
                    expected['existing-row'] = (now + 350, now + 500)

                for started_at in (now, now + 40):
                    create_app(business, state, clock=lambda: started_at)
                    with state_connection(state) as db:
                        deadlines = {digest: (idle, absolute) for digest, idle, absolute in db.execute(
                            'SELECT digest,expires,absolute_expires FROM sessions'
                        )}
                    self.assertEqual(deadlines, expected)


class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'business.sqlite3';self.state=Path(self.tmp.name)/'sessions.sqlite3'
        self.clock=[1000000]
        with patch('core.ITERATIONS',1000):
            s=Store(self.path);s.create_admin('manager','testing-password-2026');s.login('manager','testing-password-2026');s.seed_demo()
            with s.db:
                s.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'admin',salt,digest,iterations,'Administrador' FROM users WHERE name='manager'")
            s.close()
        self.client=TestClient(create_app(self.path,self.state,trusted_hosts=('testserver',),clock=lambda:self.clock[0]),client=('192.0.2.10',50000))
        self.login()

    def tearDown(self):self.client.close();self.tmp.cleanup()

    def test_busy_store_returns_503_before_login_or_rpc_dispatch(self):
        import json

        marker = 'detalle-privado-sintetico'
        busy = False

        def open_store():
            if busy:
                raise StoreBusyError(marker)
            return Store(self.path)

        app = create_app(self.path, self.state, store_factory=open_store,
                         trusted_hosts=('testserver',), clock=lambda: self.clock[0])
        with TestClient(app) as client:
            busy = True
            for path, body, headers in (
                ('/v1/login', {'name': 'manager', 'password': 'testing-password-2026'}, {}),
                ('/v1/call', {'method': 'resources'}, self.headers),
            ):
                with self.subTest(path=path), self.assertLogs('sefel.request', 'ERROR') as captured:
                    response = client.post(path, json=body, headers=headers)
                    event = json.loads(captured.records[0].getMessage())
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json(), {'detail': 'Servidor ocupado. Intenta nuevamente.'})
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(event['request_id'], response.headers['X-SEFEL-Request-ID'])
                    self.assertEqual((event['status'], event['category']), (503, 'store_busy'))
                    self.assertNotIn(marker, captured.records[0].getMessage())

            busy = False
            self.assertEqual(client.post('/v1/call', json={'method': 'resources'},
                                         headers=self.headers).status_code, 200)

    def test_request_id_correlates_failures_without_logging_request_or_exception_values(self):
        import json

        forged = 'identificador-externo-que-no-debe-registrarse'
        marker = 'detalle-privado-sintetico'
        url = '/v1/call?private=' + marker
        self.assertRegex(self.client.get('/health').headers['X-SEFEL-Request-ID'], r'^[0-9a-f]{32}$')
        with patch.object(Store, 'resources', side_effect=RuntimeError(marker)):
            with self.assertLogs('sefel.request', level='ERROR') as captured:
                response = self.client.post(url, headers={**self.headers, 'X-SEFEL-Request-ID': forged},
                                            json={'method': 'resources', 'args': [marker]})
        self.assertEqual(response.status_code, 500)
        request_id = response.headers['X-SEFEL-Request-ID']
        self.assertRegex(request_id, r'^[0-9a-f]{32}$')
        self.assertNotEqual(request_id, forged)
        log, = captured.records
        self.assertIsNone(log.exc_info)
        message = log.getMessage()
        for private in (forged, marker, self.token):
            self.assertNotIn(private, message)
        event = json.loads(message)
        self.assertEqual((event['request_id'], event['route'], event['status'], event['category']),
                         (request_id, '/v1/call', 500, 'rpc_failure'))
        self.assertEqual((event['operation'], event['level']), ('resources', 'ERROR'))
        self.assertGreaterEqual(event['duration_ms'], 0)

    def test_cli_rejects_missing_project_schema_before_starting_http(self):
        from api_server import main
        from pymysql.err import ProgrammingError

        config = self.path.with_name('maria.json')
        config.write_text('{}', encoding='utf-8')
        args = ['sefel', '--data', str(self.path), '--state', str(self.state),
                '--public-host', 'testserver', '--maria-config', str(config)]
        for missing in ('project_budget_links', 'project_client_id'):
            with self.subTest(missing=missing), patch('sys.argv', args), \
                    patch('maria_store.MariaStore') as maria, patch('uvicorn.run') as serve, \
                    patch('api_server.RotatingFileHandler'):
                checked = maria.return_value

                def execute(statement):
                    if missing in statement:
                        raise ProgrammingError(1146, 'Detalle interno del esquema de ensayo')

                checked.db.execute.side_effect = execute
                with self.assertRaisesRegex(SystemExit, '016 y 017'):
                    main()
                checked.close.assert_called_once_with()
                serve.assert_not_called()

    def test_cli_rejects_missing_resource_tax_schema_before_starting_http(self):
        from api_server import main
        from pymysql.err import ProgrammingError
        config = self.path.with_name('maria.json')
        config.write_text('{}', encoding='utf-8')
        args = ['sefel', '--data', str(self.path), '--state', str(self.state),
                '--public-host', 'testserver', '--maria-config', str(config)]
        with patch('sys.argv', args), patch('maria_store.MariaStore') as maria, \
                patch('uvicorn.run') as serve, patch('api_server.RotatingFileHandler'):
            checked = maria.return_value
            def execute(statement):
                if 'tax_treatment, cost_category' in statement:
                    raise ProgrammingError(1054, 'Columna ausente')
            checked.db.execute.side_effect = execute
            with self.assertRaisesRegex(SystemExit, '019'):
                main()
            checked.close.assert_called_once_with()
            serve.assert_not_called()

    def test_cli_rotates_technical_logs_and_keeps_business_audit(self):
        import logging
        from api_server import main

        store = Store(self.path)
        try:
            events_before = store.db.execute('SELECT COUNT(*) FROM audit').fetchone()[0]
        finally:
            store.close()

        args = ['sefel', '--data', str(self.path), '--state', str(self.state),
                '--public-host', 'testserver', '--log-max-bytes', '256', '--log-backup-count', '2']
        with patch('sys.argv', args), patch('uvicorn.run'), patch('logging.basicConfig') as configure:
            main()
        handler, = configure.call_args.kwargs['handlers']
        self.addCleanup(handler.close)
        for index in range(10):
            message = logging.LogRecord('sefel.request', logging.INFO, __file__, 0,
                                        '%d %s', (index, 'x' * 180), None)
            handler.handle(message)
        handler.close()
        self.assertEqual({path.name for path in self.path.parent.glob('server.log*')},
                         {'server.log', 'server.log.1', 'server.log.2'})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM audit').fetchone()[0], events_before)

        with patch('sys.argv', [*args, '--log-backup-count', '0']), self.assertRaises(SystemExit) as rejected:
            main()
        self.assertEqual(rejected.exception.code, 2)

    def login(self,name='manager'):
        r=self.client.post('/v1/login',json={'name':name,'password':'testing-password-2026'})
        self.assertEqual(r.status_code,200,r.text);self.token=r.json()['token'];self.headers={'Authorization':'Bearer '+self.token}
        return self.headers

    def call(self,method,*args,headers=None,**kwargs):
        selected=dict(self.headers if headers is None else headers)
        if method in WRITES and selected:
            revision=self.client.post('/v1/call',json={'method':'role'},headers=selected).headers.get('X-SEFEL-Revision')
            if revision is not None:selected['If-Match']=revision
        return self.client.post('/v1/call',json=encode({'method':method,'args':args,'kwargs':kwargs}),headers=selected)

    def test_catalog_removal_requires_permission_and_current_revision(self):
        resource = self.call('save_resource', 'DEL-1', 'Recurso de prueba', 'Material', 'kg', '1').json()
        revision = self.call('role').headers['X-SEFEL-Revision']
        self.call('save_resource', 'DEL-2', 'Otro recurso', 'Material', 'kg', '1')
        stale = self.client.post('/v1/call', json={'method': 'remove_catalog_record', 'args': ['resources', resource]},
                                 headers={**self.headers, 'If-Match': revision})
        self.assertEqual(stale.status_code, 409)
        self.login('admin')
        self.assertEqual(self.call('remove_catalog_record', 'resources', resource).status_code, 403)
        self.login('manager')
        result = self.call('remove_catalog_record', 'resources', resource)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {'deleted': True, 'deactivated': False})

    def test_supplier_offers_require_catalog_permission_and_current_revision(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            supplier = store.save_contact('Proveedor', 'PRO-SYN', 'Proveedor sintetico')
            resource = store.save_resource('REC-SYN', 'Material sintetico', 'Material', 'kg', '100')
        finally:
            store.close()
        manager = self.headers.copy()
        admin = self.login('admin').copy()
        args = (resource, supplier, 'SKU-SYN', 'Fuente declarada', '2026-12-01', '1', 'kg', '110', 'CLP', 'neto')
        self.assertEqual(self.call('record_supplier_offer', *args, headers=admin).status_code, 403)
        created = self.call('record_supplier_offer', *args, headers=manager)
        self.assertEqual(created.status_code, 200, created.text)
        offer = created.json()
        self.assertEqual(self.call('supplier_offers', resource, headers=admin).status_code, 403)
        self.assertEqual(self.call('supplier_offers', resource, headers=manager).json()[0]['id'], offer)
        stale_revision = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('save_resource', 'REC-OTH', 'Otro material', 'Material', 'un', '1', headers=manager).status_code, 200)
        stale = self.client.post('/v1/call', headers={**manager, 'If-Match':stale_revision}, json={'method':'apply_supplier_offer','args':[resource,offer,'kg','100']})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.call('apply_supplier_offer', resource, offer, 'kg', '99', headers=manager).status_code, 422)
        self.assertEqual(self.call('apply_supplier_offer', resource, offer, 'kg', '100', headers=manager).status_code, 200)
        history = self.call('resource_price_changes', resource, headers=manager)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()[0]['offer_id'], offer)

    def test_quote_validity_read_api_respects_commercial_roles(self):
        manager = self.headers.copy()
        store = Store(self.path)
        try:
            store.actor = 'manager'
            bid = store.save_budget('', '2028-02-01', 'Obra sintética', 'Cliente sintético')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue_quote_with_validity(bid, '2028-02-01', 30)
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'terrain',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='manager'")
        finally:
            store.close()
        self.assertEqual(self.call('quote_validity_days', headers=manager).json(), 30)
        status = self.call('quote_validity', bid, '2028-02-20', 10, headers=manager)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()['status'], 'vence_pronto')
        self.assertTrue(any(row['id'] == bid for row in self.call('expiring_quotes', '2028-02-20', 10, headers=manager).json()))
        self.assertEqual(self.call('quote_validity', bid, 'fecha-invalida', 10, headers=manager).status_code, 422)
        for account in ('admin', 'terrain'):
            headers = self.login(account).copy()
            for method, args in [('quote_validity_days', ()), ('quote_validity', (bid, '2028-02-20', 10)), ('expiring_quotes', ('2028-02-20', 10))]:
                with self.subTest(account=account, method=method):
                    self.assertEqual(self.call(method, *args, headers=headers).status_code, 403)
        self.assertEqual(self.call('expiring_quotes', '2028-02-20', 10, headers={}).status_code, 401)

    def test_global_search_enforces_role_and_session(self):
        self.assertEqual(self.call('global_search', 'seed').status_code, 200)
        self.assertEqual(self.call('global_search', 'x').status_code, 422)
        self.assertEqual(self.call('global_search', 'seed', headers={}).status_code, 401)
        admin = self.login('admin').copy()
        self.assertEqual(self.call('global_search', 'seed', headers=admin).status_code, 403)

    def test_budget_issue_automatically_classifies_draft_and_preserves_vat(self):
        with closing(Store(self.path)) as store:
            store.actor = 'manager'
            bid = store.save_budget('AUTO-IVA', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
        current = self.call('budget', bid)
        revision = current.headers['X-SEFEL-Budget-Revision']
        emitted = self.client.post('/v1/call', headers={**self.headers, 'If-Match': revision},
            json={'method': 'issue_classified_with_validity', 'args': [bid, '2026-12-18', 7]})
        self.assertEqual(emitted.status_code, 200, emitted.text)
        pricing = self.call('budget_sale_pricing', bid).json()
        from decimal import Decimal
        self.assertEqual(Decimal(pricing['net']) + Decimal(pricing['vat']), Decimal(pricing['gross_total']))
        self.assertEqual(self.call('budget', bid).json()['status'], 'Emitido')

    def test_budget_tax_classification_requires_fresh_revision_and_commercial_access(self):
        with closing(Store(self.path)) as store:
            store.actor = 'manager'
            bid = store.save_budget('TAX-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
        owner = self.headers.copy()
        response = self.call('budget_tax_components', bid, headers=owner)
        self.assertEqual(response.status_code, 200, response.text)
        resource = response.json()[0]
        self.assertIn(resource['tax_treatment'], ('creditable_included', 'full_cost'))
        revision = response.headers['X-SEFEL-Budget-Revision']
        self.assertEqual(self.call('budget_sale_pricing', bid, headers=owner).json()['calculation_version'], 'classified-v1')
        self.assertEqual(self.call('budget', bid, headers=owner).json()['status'], 'En elaboración')
        payload = {'method': 'set_budget_component_tax', 'args': [bid, resource['id'], 'creditable_included']}
        self.assertEqual(self.client.post('/v1/call', headers=owner, json=payload).status_code, 409)
        saved = self.client.post('/v1/call', headers={**owner, 'If-Match': revision}, json=payload)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(self.client.post('/v1/call', headers={**owner, 'If-Match': revision}, json=payload).status_code, 409)
        updated = self.call('budget_tax_components', bid, headers=owner)
        self.assertEqual(updated.json()[0]['tax_treatment'], 'creditable_included')
        technical = self.login('admin').copy()
        self.assertEqual(self.call('budget_tax_components', bid, headers=technical).status_code, 403)
        self.assertEqual(self.client.post('/v1/call', headers={**technical, 'If-Match': updated.headers['X-SEFEL-Budget-Revision']}, json=payload).status_code, 403)
        for component in updated.json()[1:]:
            current = self.call('budget_tax_components', bid, headers=owner)
            change = {'method': 'set_budget_component_tax', 'args': [bid, component['id'], 'full_cost']}
            self.assertEqual(self.client.post('/v1/call', headers={**owner, 'If-Match': current.headers['X-SEFEL-Budget-Revision']}, json=change).status_code, 200)
        current = self.call('budget_tax_components', bid, headers=owner)
        labor = next(component for component in current.json() if component['category'] == 'Mano de obra')
        category = {'method': 'set_budget_component_category', 'args': [bid, labor['id'], 'Ingeniería']}
        changed = self.client.post('/v1/call', headers={**owner, 'If-Match': current.headers['X-SEFEL-Budget-Revision']}, json=category)
        self.assertEqual(changed.status_code, 200, changed.text)
        current = self.call('budget_tax_components', bid, headers=owner)
        self.assertEqual(next(item for item in current.json() if item['id'] == labor['id'])['cost_category'], 'Ingeniería')
        price = {'method': 'set_budget_sale_pricing', 'args': [bid, '119000.00', '5000.00']}
        priced = self.client.post('/v1/call', headers={**owner, 'If-Match': current.headers['X-SEFEL-Budget-Revision']}, json=price)
        self.assertEqual(priced.status_code, 200, priced.text)
        self.assertEqual((priced.json()['gross_total'], priced.json()['vat']), ('119000.00', '19000.00'))
        self.assertGreater(float(priced.json()['costs_by_category']['Ingeniería']), 0)
        current = self.call('budget_tax_components', bid, headers=owner)
        valid_issue = {'method': 'issue_classified_with_validity', 'args': [bid, '2026-12-18', 7]}
        invalid_issue = {'method': 'issue_classified_with_validity', 'args': [bid, '2026-02-30', 7]}
        issue_headers = {**owner, 'If-Match': current.headers['X-SEFEL-Budget-Revision']}
        self.assertEqual(self.client.post('/v1/call', headers=issue_headers, json=invalid_issue).status_code, 422)
        self.assertEqual(self.call('budget', bid, headers=owner).json()['status'], 'En elaboración')
        issued = self.client.post('/v1/call', headers=issue_headers, json=valid_issue)
        self.assertEqual(issued.status_code, 200, issued.text)
        validity = self.call('quote_validity', bid, '2026-12-18', 1, headers=owner).json()
        self.assertEqual((validity['days'], validity['valid_from'], validity['valid_until']), (7, '2026-12-18', '2026-12-24'))
        self.assertEqual(self.call('budget', bid, headers=owner).json()['status'], 'Emitido')
        self.assertEqual(self.call('budget_sale_pricing', bid, headers=owner).json()['calculation_version'], 'classified-v1')
        from io import BytesIO
        from pypdf import PdfReader
        pdf = decode(self.call('document_bytes', bid, headers=owner).json())
        text = ''.join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
        self.assertIn('119.000,00', text)
        self.assertIn('19.000,00', text)
        self.assertIn('sefel.ltda@gmail.com', text)
        self.assertIn('COTIZACIÓN VÁLIDA POR 7 DÍAS', text)
        self.assertEqual(decode(self.call('document_bytes', bid, headers=owner).json()), pdf)

    def test_project_state_requires_owner_and_audits_reversal(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'colleague',salt,digest,iterations,'Cargo Mayor' FROM users WHERE name='manager'")
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
            bid = store.save_budget('STATE-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-synthetic')
            store.mark_sent(bid)
            pid = store.projects()[0]['id']
        finally:
            store.close()
        owner = self.headers.copy()
        colleague = self.login('colleague').copy()
        self.assertEqual(self.call('advance_project', pid, 'Proyecto Aprobado', headers=colleague).status_code, 403)
        self.assertEqual(self.call('advance_project', pid, 'Proyecto Aprobado', headers=owner).status_code, 200)
        self.assertEqual(self.call('advance_project', pid, 'Enviado a cliente', headers=owner).status_code, 422)
        reason = 'Corrección solicitada'.ljust(500, 'x')
        self.assertEqual(self.call('advance_project', pid, 'Enviado a cliente', reason, headers=owner).status_code, 200)
        with closing(Store(self.path)) as store:
            row = store.db.execute("SELECT detail FROM audit WHERE detail LIKE ? ORDER BY id DESC LIMIT 1", ('%Corrección solicitada%',)).fetchone()
            self.assertIsNotNone(row)
            self.assertTrue(row['detail'].endswith(reason))

    def test_sodimac_catalog_requires_session_and_refresh_permission(self):
        endpoint = '/v1/sodimac/catalog'
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.assertEqual(self.client.post(endpoint).status_code, 401)
        empty = self.client.get(endpoint, headers=self.headers)
        self.assertEqual(empty.status_code, 200, empty.text)
        self.assertEqual(empty.json()['coverage'], 'sin_actualizar')
        sample = {'observed_at': '2026-12-19T12:00:00+00:00', 'categories': ['ferreteria'], 'coverage': 'primera_pagina', 'products': []}
        with patch('sodimac_catalog_refresh.refresh', return_value=sample) as updated:
            result = self.client.post(endpoint, headers=self.headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json(), {'status': 'updating'})
            updated.assert_called_once()
        technical = self.login('admin')
        self.assertEqual(self.client.post(endpoint, headers=technical).status_code, 403)

    def test_sodimac_index_requires_permission_and_validates_search(self):
        endpoint = '/v1/sodimac/catalog-v2'
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.assertEqual(self.client.post(endpoint).status_code, 401)
        self.assertEqual(self.client.delete(endpoint).status_code, 401)
        self.assertEqual(self.client.get(endpoint, headers=self.headers).json()['total'], 0)
        self.assertEqual(self.client.get(endpoint + '?offset=-1', headers=self.headers).status_code, 422)
        technical = self.login('admin')
        self.assertEqual(self.client.post(endpoint, headers=technical).status_code, 403)
        self.assertEqual(self.client.delete(endpoint, headers=technical).status_code, 403)

    def test_sodimac_index_can_stop_without_parallel_refresh(self):
        from threading import Event
        started, release, finished = Event(), Event(), Event()
        def slow_batch(path, stop):
            started.set()
            try:
                if not release.wait(5):
                    raise RuntimeError('timeout')
                self.assertTrue(stop.is_set())
                return {'finished': False}
            finally:
                finished.set()
        self.addCleanup(release.set)
        with patch('sodimac_catalog_index.update_batch', side_effect=slow_batch):
            endpoint = '/v1/sodimac/catalog-v2'
            self.assertEqual(self.client.post(endpoint, headers=self.headers).status_code, 200)
            self.assertTrue(started.wait(3))
            self.assertEqual(self.client.post('/v1/sodimac/catalog', headers=self.headers).status_code, 409)
            self.assertEqual(self.client.delete(endpoint, headers=self.headers).json()['status'], 'stopping')
            release.set()
            self.assertTrue(finished.wait(3))

    def test_sodimac_index_search_after_mocked_refresh(self):
        from threading import Event
        from sodimac_catalog_index import update_batch
        from test_sodimac_catalog_index import listing
        finished = Event()
        def fake_source(url, limit):
            if url.endswith('/robots.txt'):
                return 'User-agent: *\nAllow: /'
            page = int(url.rsplit('=', 1)[1]) if '?page=' in url else 1
            return listing(page)
        def fake_batch(path, stop):
            try:
                return update_batch(path, fetcher=fake_source, pause=lambda _: None, stop=stop)
            finally:
                finished.set()
        with patch('sodimac_catalog_index.update_batch', side_effect=fake_batch):
            self.assertEqual(self.client.post('/v1/sodimac/catalog-v2', headers=self.headers).status_code, 200)
            self.assertTrue(finished.wait(5))
            result = self.client.get('/v1/sodimac/catalog-v2?q=SKU-2', headers=self.headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()['products'][0]['name'], 'Producto 2')

    def test_sodimac_refresh_runs_in_background_and_blocks_parallel_refresh(self):
        from threading import Event
        started, release, finished = Event(), Event(), Event()
        def slow_refresh(path):
            started.set()
            try:
                if not release.wait(5):
                    raise RuntimeError('timeout')
            finally:
                finished.set()
        self.addCleanup(release.set)
        with patch('sodimac_catalog_refresh.refresh', side_effect=slow_refresh):
            response = self.client.post('/v1/sodimac/catalog', headers=self.headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(started.wait(2))
            self.assertEqual(self.client.get('/v1/sodimac/catalog', headers=self.headers).json()['status'], 'updating')
            self.assertEqual(self.client.post('/v1/sodimac/catalog', headers=self.headers).status_code, 409)
            release.set()
            self.assertTrue(finished.wait(2))

    def test_project_log_enforces_scope_and_current_revision(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'terrain',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='manager'")
            bid = store.save_budget('LOG-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-synthetic')
            store.mark_sent(bid)
            pid = store.projects()[0]['id']
            with store.db:
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
            store.advance_project(pid, 'Proyecto Aprobado')
            with store.db:
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'terrain'))
        finally:
            store.close()
        manager = self.headers.copy()
        terrain = self.login('terrain').copy()
        admin = self.login('admin').copy()
        self.assertEqual(self.call('project_log', pid, headers=admin).status_code, 403)
        self.assertEqual(self.call('add_project_log_entry', pid, 'Avance registrado', headers=terrain).status_code, 200)
        self.assertEqual(self.call('project_log', pid, headers=terrain).json()[0]['body'], 'Avance registrado')
        invalid_cursor = self.call('project_log', pid, 2**63, headers=terrain)
        self.assertEqual(invalid_cursor.status_code, 422)
        self.assertIn('cursor', invalid_cursor.json()['detail'])
        revision = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('add_project_log_entry', pid, 'Otra observación', headers=manager).status_code, 200)
        stale = self.client.post('/v1/call', headers={**terrain, 'If-Match':revision}, json={'method':'add_project_log_entry','args':[pid,'Obsoleto']})
        self.assertEqual(stale.status_code, 409)
        store = Store(self.path)
        try:
            with store.db:
                store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'terrain'))
        finally:
            store.close()
        self.assertEqual(self.call('project_log', pid, headers=terrain).status_code, 403)
        self.assertEqual(self.call('add_project_log_entry', pid, 'Sin acceso', headers=terrain).status_code, 403)

    def test_project_progress_rpc_enforces_scope_and_revision(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'terrain',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='manager'")
            bid = store.save_budget('PROGRESS-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            line = store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (bid,)).fetchone()['id']
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-synthetic')
            store.mark_sent(bid)
            pid = store.projects()[0]['id']
            with store.db:
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'terrain'))
        finally:
            store.close()
        manager = self.headers.copy()
        terrain = self.login('terrain').copy()
        admin = self.login('admin').copy()
        self.assertEqual(self.call('project_progress', pid, headers=admin).status_code, 403)
        self.assertEqual(self.call('add_project_progress', pid, line, '25', 'Informe', headers=terrain).status_code, 200)
        result = decode(self.call('project_progress', pid, headers=terrain).json())
        self.assertEqual(result['overall'], Decimal('25'))
        self.assertNotIn('unit_price', result['lines'][0])
        revision = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('add_project_progress', pid, line, '30', '', headers=manager).status_code, 200)
        stale = self.client.post('/v1/call', headers={**terrain, 'If-Match':revision},
                                 json={'method':'add_project_progress','args':[pid,line,'80','']})
        self.assertEqual(stale.status_code, 409)
        from contextlib import closing
        with closing(Store(self.path)) as store, store.db:
            store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?', (pid, 'terrain'))
        self.assertEqual(self.call('project_progress', pid, headers=terrain).status_code, 403)
        self.assertEqual(self.call('add_project_progress', pid, line, '80', '', headers=terrain).status_code, 403)

    def test_budget_total_revision_matches_the_budget_and_lines(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            bid = store.save_budget('TOTAL-REV', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
        finally:
            store.close()
        budget = self.call('budget', bid)
        lines = self.call('lines', bid)
        total = self.call('total', bid)
        self.assertEqual(total.status_code, 200)
        self.assertEqual(total.headers['X-SEFEL-Budget-Revision'], budget.headers['X-SEFEL-Budget-Revision'])
        self.assertEqual(total.headers['X-SEFEL-Budget-Revision'], lines.headers['X-SEFEL-Budget-Revision'])
        self.assertEqual(self.call('total', 999999).status_code, 422)

    def test_revision_rpc_preserves_original_and_rejects_stale_writes(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            original = store.save_budget('REV-ORIG', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(original, store.items()[0]['id'], '1')
            store.issue(original)
            store.document_bytes(original, b'%PDF-synthetic')
        finally:
            store.close()
        manager = self.headers.copy()
        admin = self.login('admin').copy()
        self.assertEqual(self.call('create_budget_revision', original, '2026-12-02', headers=admin).status_code, 403)
        before = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        created = self.call('create_budget_revision', original, '2026-12-02', headers=manager)
        self.assertEqual(created.status_code, 200, created.text)
        revision = created.json()
        history = self.call('budget_revision_history', original, headers=manager)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()[-1]['id'], revision)
        self.assertEqual(history.json()[-1]['parent_id'], original)
        stale = self.client.post('/v1/call', headers={**manager, 'If-Match':before}, json={'method':'create_budget_revision','args':[original,'2026-12-03']})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.call('budget', original, headers=manager).json()['status'], 'Emitido')

    def test_expense_review_requires_authorized_reviewer_and_current_revision(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) SELECT 'terrain',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='manager'")
            bid = store.save_budget('REV-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-synthetic')
            store.mark_sent(bid)
            pid = store.projects()[0]['id']
            with store.db:
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
            store.advance_project(pid, 'Proyecto Aprobado')
            with store.db:
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'terrain'))
            store.actor = 'terrain'
            eid = store.add_expense(pid, 'Material', '2026-12-02', 'Compra', '15.23')
        finally:
            store.close()
        manager = self.headers.copy()
        terrain = self.login('terrain').copy()
        admin = self.login('admin').copy()
        self.assertEqual(self.call('review_expense', pid, eid, 'aprobado', headers=terrain).status_code, 403)
        self.assertEqual(self.call('review_expense', pid, eid, 'aprobado', headers=admin).status_code, 403)
        self.assertEqual(self.call('review_expense', pid + 99999, eid, 'aprobado', headers=manager).status_code, 422)
        self.assertEqual(self.call('review_expense', pid, eid, 'rechazado', headers=manager).status_code, 422)
        old = self.client.post('/v1/call', json={'method':'role'}, headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('save_resource', 'REV-A', 'Recurso', 'Material', 'un', '1', headers=manager).status_code, 200)
        stale = self.client.post('/v1/call', headers={**manager, 'If-Match':old}, json={'method':'review_expense','args':[pid,eid,'aprobado']})
        self.assertEqual(stale.status_code, 409)
        before = self.call('cost_summary', pid, headers=manager).json()[0]['actual']
        reviewed = self.call('review_expense', pid, eid, 'aprobado', headers=manager)
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        self.assertEqual(reviewed.json()['review_status'], 'aprobado')
        after = self.call('cost_summary', pid, headers=manager).json()[0]['actual']
        self.assertEqual(decode(after) - decode(before), Decimal('15.23'))
        self.assertEqual(self.call('review_expense', pid, eid, 'aprobado', headers=manager).status_code, 422)

    def test_catalog_import_transport_checks_permissions_revision_and_preview(self):
        from resource_import import resource_template
        content = resource_template('csv') + 'Arena sintética;Material;m3;123.45\n'.encode()
        root = '/v1/catalog/import/recursos/csv'
        owner = self.headers.copy()
        template = self.client.get(root + '/template', headers=owner)
        self.assertEqual(template.status_code, 200)
        self.assertEqual(template.content, resource_template('csv'))
        preview = self.client.post(root + '/preview', headers=owner, content=content)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()['errors'], [])
        digest, revision = preview.json()['sha256'], preview.headers['X-SEFEL-Revision']
        unauthorized = self.login('admin')
        self.assertEqual(self.client.post(root + '/preview', headers=unauthorized, content=content).status_code, 403)
        preview = self.client.post(root + '/preview', headers=owner, content=content)
        digest, revision = preview.json()['sha256'], preview.headers['X-SEFEL-Revision']
        stale = self.client.post(root + '/confirm', headers={**owner, 'If-Match':'outdated', 'X-SEFEL-Import-SHA256':digest}, content=content)
        self.assertEqual(stale.status_code, 409)
        altered = self.client.post(root + '/confirm', headers={**owner, 'If-Match':revision, 'X-SEFEL-Import-SHA256':digest}, content=content + b' ')
        self.assertEqual(altered.status_code, 422)
        confirmed = self.client.post(root + '/confirm', headers={**owner, 'If-Match':revision, 'X-SEFEL-Import-SHA256':digest}, content=content)
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertEqual(len(confirmed.json()['created']), 1)
        self.assertEqual(self.client.post(root + '/preview', headers=owner, content=b'x' * (1_048_576 + 1)).status_code, 413)

    def test_financial_idempotency_replays_without_stale_revision_but_rejects_new_writes(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            bid = store.save_budget('IDEM-API', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-synthetic')
            store.mark_sent(bid)
            pid = store.projects()[0]['id']
            with store.db:
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
            store.advance_project(pid, 'Proyecto Aprobado')
        finally:
            store.close()
        capabilities = self.call('client_capabilities')
        self.assertEqual(capabilities.status_code, 200)
        self.assertIn('financial-idempotency-v1', capabilities.json())
        self.assertEqual(self.call('client_capabilities', headers={}).status_code, 401)
        revision = self.call('role').headers['X-SEFEL-Revision']
        headers = {**self.headers, 'If-Match':revision, 'Idempotency-Key':'a' * 24}
        payload = {'method':'add_expense','args':[pid,'Material','2026-12-02','Compra','15.23']}
        first = self.client.post('/v1/call', headers=headers, json=payload)
        self.assertEqual(first.status_code, 200, first.text)
        replay = self.client.post('/v1/call', headers=headers, json=payload)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(first.json(), replay.json())
        changed = self.client.post('/v1/call', headers=headers, json={**payload, 'args':[pid,'Material','2026-12-02','Compra','16']})
        self.assertEqual(changed.status_code, 409)
        new = self.client.post('/v1/call', headers={**headers, 'Idempotency-Key':'b' * 24}, json=payload)
        self.assertEqual(new.status_code, 409)
        self.assertEqual(len(self.call('expenses', pid).json()), 1)
        self.assertEqual(self.client.post('/v1/call', headers={**self.headers,'Idempotency-Key':'short'}, json=payload).status_code, 422)
        self.assertEqual(self.client.post('/v1/call', headers=headers, json={'method':'resources'}).status_code, 422)
        current = self.call('role').headers['X-SEFEL-Revision']
        key = 'synthetic_commitment_123'
        commit = {'method':'add_commitment', 'args':[pid,'Material','Reserva','50']}
        commit_headers = {**self.headers, 'If-Match':current, 'Idempotency-Key':key}
        first_commit = self.client.post('/v1/call', headers=commit_headers, json=commit)
        self.assertEqual(first_commit.status_code, 200, first_commit.text)
        repeat_commit = self.client.post('/v1/call', headers=commit_headers, json=commit)
        self.assertEqual(repeat_commit.json(), first_commit.json())
        self.assertEqual(len(self.call('commitments', pid).json()), 1)

    def test_project_attachment_transport_enforces_scope_revision_and_integrity(self):
        import io
        from PIL import Image
        stream = io.BytesIO()
        Image.new('RGB', (8, 8), (10, 120, 200)).save(stream, format='PNG')
        content = stream.getvalue()
        store = Store(self.path)
        try:
            store.actor = 'manager'
            bid = store.save_budget('ATTACH', '2026-12-01', 'Obra', 'Cliente')
            store.add_line(bid, store.items()[0]['id'], '1')
            store.issue(bid); store.document_bytes(bid, b'%PDF-synthetic'); store.mark_sent(bid)
            pid = store.projects()[0]['id']
            with store.db:
                store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'manager')")
            store.advance_project(pid, 'Proyecto Aprobado')
            expense = store.add_expense(pid, 'Material', '2026-12-02', 'Compra', '15.23')
        finally:
            store.close()
        owner = self.headers.copy()
        root = f'/v1/projects/{pid}/expenses/{expense}/receipts'
        revision = self.call('role', headers=owner).headers['X-SEFEL-Revision']
        headers = {**owner, 'If-Match':revision, 'X-SEFEL-Filename':'boleta.png'}
        import base64
        corrupt = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII=')
        self.assertEqual(self.client.post(root, headers=headers, content=corrupt).status_code, 422)
        uploaded = self.client.post(root, headers=headers, content=content)
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        identifier = uploaded.json()['id']
        self.assertEqual(self.client.post(root, headers=headers, content=content).status_code, 409)
        listing = self.client.get(root, headers=owner)
        self.assertEqual(len(listing.json()), 1)
        downloaded = self.client.get(f'{root}/{identifier}', headers=owner)
        self.assertEqual(downloaded.content, content)
        self.assertEqual(downloaded.headers['content-type'], 'image/png')
        admin = self.login('admin')
        self.assertEqual(self.client.get(root, headers=admin).status_code, 403)
        self.assertEqual(self.client.get(f'/v1/projects/{pid}/expenses/{expense + 999}/receipts/{identifier}', headers=owner).status_code, 422)

    def test_cannot_run_sql_or_provision_over_network(self):
        for method in ['rows','db','create_admin','migrate','__init__','close']:
            self.assertEqual(self.call(method).status_code,404)
        self.assertEqual(self.call('resources',headers={}).status_code,401)
        self.assertEqual(self.client.post('/v1/login',json={'name':"' OR 1=1 --",'password':'anything'}).status_code,401)

    def test_simultaneous_sessions_see_same_committed_data(self):
        first=self.headers.copy();second=self.login()
        r=self.call('save_resource','NET-1','Recurso remoto','Material','un','1000',headers=first)
        self.assertEqual(r.status_code,200,r.text)
        self.assertTrue(any(r['code']=='NET-1' for r in self.call('resources',headers=second).json()))
        self.assertNotEqual(first,second)

    def test_permissions_and_revocation(self):
        business=self.headers.copy();security=self.login('admin')
        self.assertEqual(self.call('resources').status_code,403)
        self.assertEqual(self.call('accounts',headers=business).status_code,403)
        self.assertEqual(self.call('block_account','manager').status_code,200)
        self.assertEqual(self.call('budgets',headers=business).status_code,403)

    def test_expiry_logout_and_tokens_not_stored_plain(self):
        with state_connection(self.state) as db:
            digests=[r[0] for r in db.execute('SELECT digest FROM sessions')]
        self.assertNotIn(self.token,digests)
        self.assertEqual(self.client.post('/v1/logout',headers=self.headers).status_code,200)
        self.assertEqual(self.call('resources').status_code,401)
        self.login();self.clock[0]+=1801
        self.assertEqual(self.call('resources').status_code,401)

    def test_account_lock_allows_admin_from_same_ip(self):
        business=self.headers.copy()
        for _ in range(3):
            self.assertEqual(self.client.post('/v1/login',json={'name':'manager','password':'wrong'}).status_code,401)
        self.assertEqual(self.client.post('/v1/login',json={'name':'manager','password':'testing-password-2026'}).status_code,401)
        self.assertEqual(self.call('resources',headers=business).status_code,403)
        self.login('admin')
        self.assertEqual(self.call('ip_blocks').json(),[])
        self.assertEqual(self.call('unblock_account','manager').status_code,200)
        self.login('manager')
        self.assertEqual(self.call('resources').status_code,200)

    def test_pdf_generated_server_side_and_conserved(self):
        iid=self.call('items').json()[0]['id']
        bid=self.call('save_budget','NET-B','2026-11-24','Proyecto','Cliente').json()
        self.assertEqual(self.call('add_line',bid,iid,'2').status_code,200)
        components = self.call('budget_tax_components', bid).json()
        for component in components:
            current = self.call('budget_tax_components', bid)
            result = self.client.post('/v1/call', headers={**self.headers, 'If-Match': current.headers['X-SEFEL-Budget-Revision']},
                json={'method': 'set_budget_component_tax', 'args': [bid, component['id'], 'full_cost']})
            self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.call('issue',bid).status_code,200)
        original=decode(self.call('document_bytes',bid).json());self.assertTrue(original.startswith(b'%PDF-'))
        self.assertEqual(self.call('document_bytes',bid,encode(b'%PDF-forged')).status_code,403)
        self.assertEqual(decode(self.call('document_bytes',bid).json()),original)
        self.assertEqual(self.call('save_budget','NEW','2026-11-24','Changed','Client',bid).status_code,422)

    def test_draft_deletion_requires_commercial_permission_and_current_revision(self):
        created = self.call('save_budget', 'DEL-B', '2026-12-18', 'Proyecto', 'Cliente')
        self.assertEqual(created.status_code, 200, created.text)
        bid = created.json()
        stale = self.call('role').headers['X-SEFEL-Revision']
        self.call('save_budget', 'OTHER', '2026-12-18', 'Otro', 'Cliente')
        response = self.client.post('/v1/call', json={'method': 'delete_draft_budget', 'args': [bid]},
                                    headers={**self.headers, 'If-Match': stale})
        self.assertEqual(response.status_code, 409)
        self.login('admin')
        self.assertEqual(self.call('delete_draft_budget', bid).status_code, 403)
        self.login('manager')
        self.assertEqual(self.call('delete_draft_budget', bid).json(), {'deleted': True})

    def test_input_host_and_wire(self):
        self.assertEqual(decode(encode({'money':Decimal('0.50'),'pdf':b'%PDF'})),{'money':Decimal('0.50'),'pdf':b'%PDF'})
        self.assertEqual(self.call('resources','',category='missing',unexpected=True).status_code,422)
        self.assertEqual(self.client.get('/health',headers={'Host':'untrusted.example'}).status_code,400)
        self.assertEqual(self.client.get('/health').headers.get('cache-control'),'no-store')
        self.assertEqual(self.client.get('/docs').status_code,404)
        invalid_password='sensitive-test-input-'*20
        response=self.client.post('/v1/login',json={'name':'manager','password':invalid_password})
        self.assertEqual(response.status_code,422)
        self.assertNotIn(invalid_password,response.text)
        response=self.client.post('/v1/login',content=b'x'*65537,headers={'Content-Type':'application/json'})
        self.assertEqual(response.status_code,413)

    def test_stale_write_rejected_without_overwrite(self):
        stale=self.call('resources').headers['X-SEFEL-Revision']
        self.assertEqual(self.call('save_resource','OTHER','Otra sesión','Material','un','10').status_code,200)
        result=self.client.post('/v1/call',headers={**self.headers,'If-Match':stale},json={'method':'save_resource','args':['STALE','Desactualizado','Material','un','1']})
        self.assertEqual(result.status_code,409)
        self.assertFalse(any(r['code']=='STALE' for r in self.call('resources').json()))

    def test_session_inactivity_boundary_and_concurrent_session_limit(self):
        t0=self.clock[0]
        # Sin cabecera X-SEFEL-User-Activity: 1, vence por inactividad inicial a los 900s (15 min)
        self.clock[0]=t0+899
        self.assertEqual(self.call('role').status_code,200)
        self.clock[0]=t0+900
        self.assertEqual(self.call('role').status_code,401)

        # Con X-SEFEL-User-Activity: 1, renueva ventana de 900s acotada al tope absoluto de 1800s
        self.login()
        t1=self.clock[0]
        self.clock[0]=t1+600
        self.assertEqual(self.client.post('/v1/call',headers={**self.headers,'X-SEFEL-User-Activity':'1'},json={'method':'role'}).status_code,200)
        self.clock[0]=t1+1499
        self.assertEqual(self.call('role').status_code,200)
        self.clock[0]=t1+1500
        self.assertEqual(self.call('role').status_code,401)

        self.login()
        t2=self.clock[0]
        self.clock[0]=t2+800
        self.assertEqual(self.client.post('/v1/call',headers={**self.headers,'X-SEFEL-User-Activity':'1'},json={'method':'role'}).status_code,200)
        self.clock[0]=t2+1400
        self.assertEqual(self.client.post('/v1/call',headers={**self.headers,'X-SEFEL-User-Activity':'1'},json={'method':'role'}).status_code,200)
        self.clock[0]=t2+1800
        self.assertEqual(self.call('role').status_code,401)

        tokens=[]
        for offset in range(6):
            self.clock[0]=t2+2000+offset
            resp=self.client.post('/v1/login',json={'name':'manager','password':'testing-password-2026'},headers={'X-SEFEL-Device':f'Caja-{offset}'})
            self.assertEqual(resp.status_code,200,resp.text)
            self.assertEqual(resp.json()['idle_timeout'],900)
            tokens.append({'Authorization':'Bearer '+resp.json()['token']})
        self.assertEqual(self.call('role',headers=tokens[0]).status_code,401)
        for idx in range(1,6):
            self.assertEqual(self.call('role',headers=tokens[idx]).status_code,200)
        self.assertEqual(self.client.post('/v1/logout',headers=tokens[5]).status_code,200)
        self.assertEqual(self.call('role',headers=tokens[5]).status_code,401)
        self.assertEqual(self.call('role',headers=tokens[4]).status_code,200)


    def test_login_failure_does_not_disclose_account_existence_or_lockout(self):
        for _ in range(4):
            known = self.client.post('/v1/login', json={'name': 'manager', 'password': 'incorrecta'})
            unknown = self.client.post('/v1/login', json={'name': 'cuenta-inexistente', 'password': 'incorrecta'})
            self.assertEqual(known.status_code, 401)
            self.assertEqual((known.status_code, known.json()), (unknown.status_code, unknown.json()))

    def test_account_lock_survives_api_restart(self):
        for _ in range(3):
            self.client.post('/v1/login', json={'name': 'manager', 'password': 'incorrecta'})
        self.client.close()
        self.client = TestClient(create_app(self.path, self.state, trusted_hosts=('testserver',),
                                            clock=lambda: self.clock[0]), client=('192.0.2.10', 50000))
        response = self.client.post('/v1/login', json={'name': 'manager', 'password': 'testing-password-2026'})
        self.assertEqual(response.status_code, 401)

    def test_second_factor_attempt_limit_resets_in_next_window(self):
        from admin_totp import allow_factor_attempt
        for _ in range(5):
            with state_connection(self.state) as db:
                self.assertTrue(allow_factor_attempt(db, 'admin', 100))
        with state_connection(self.state) as db:
            self.assertFalse(allow_factor_attempt(db, 'admin', 100))
        with state_connection(self.state) as db:
            self.assertTrue(allow_factor_attempt(db, 'admin', 120))


if __name__=='__main__':unittest.main()
