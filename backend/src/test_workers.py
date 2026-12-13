import json
import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app, state_connection
from core import Store
from wire import decode
from workers import normalize_rut


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        store = Store(self.path)
        try:
            with patch('core.ITERATIONS', 1000):
                store.initialize_owner('propietario', 'clave-ficticia-propietario')
            self.assertEqual(store.db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)
            with self.assertRaises(ValueError):
                store.initialize_owner('duplicado', 'clave-ficticia-propietario')
        finally:
            store.close()
        scope = patch('core.ITERATIONS', 1000)
        scope.start()
        self.addCleanup(scope.stop)
        self.client = TestClient(self.make_app(),
                                 base_url='http://localhost')
        self.addCleanup(self.client.close)
        self.owner = self.login('propietario', 'clave-ficticia-propietario').json()['token']

    def make_app(self):
        self.factory = lambda: Store(self.path)
        return create_app(self.path, Path(self.tmp.name) / 'sessions.sqlite3', store_factory=self.factory)

    def login(self, name, password):
        return self.client.post('/v1/login', json={'name': name, 'password': password})

    def test_open_registration_requires_approval_and_preserves_pending_credentials(self):
        fields = dict(rut='12.345.678-5', first_name='Trabajadora', last_name='Ejemplo',
                      email='trabajadora@example.test', password='clave-ficticia-trabajadora')
        self.assertEqual(self.client.post('/v1/register', json=fields).status_code, 202)
        self.assertEqual(self.client.post('/v1/register', json={
            **fields, 'password': 'otra-clave-ficticia',
        }).status_code, 202)
        self.assertEqual(self.login(fields['rut'], fields['password']).status_code, 401)
        store = self.factory()
        try:
            store.actor = 'propietario'
            records = store.worker_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]['state'], 'pending')
            store.review_worker(records[0]['id'], 'approve', 'Jefe de Terreno')
        finally:
            store.close()
        self.assertEqual(self.login(fields['rut'], 'otra-clave-ficticia').status_code, 401)
        self.assertEqual(self.login(fields['rut'], fields['password']).status_code, 200)

    def test_project_assignment_filters_terrain_requests_and_revokes_immediately(self):
        from documents import build_pdf

        rut = '12.345.678-5'
        password = 'credencial-ficticia-terreno'
        store = self.factory()
        try:
            store.submit_worker(rut, None, 'Persona', 'Ejemplo', 'obra@example.test', password)
            store.actor = 'propietario'
            worker_id = store.worker_records()[0]['id']
            store.review_worker(worker_id, 'approve', 'Jefe de Terreno')
            resource = store.save_resource(None, 'Hormigón', 'Material', 'm³', '100')
            item = store.save_item(None, 'Radier', 'Solera de hormigón', 'm²')
            store.set_component(item, resource, '0.1')
            client = store.save_contact('Cliente', None, 'Construcciones del Valle')
            for name in ('Centro comunitario', 'Edificio municipal'):
                bid = store.save_budget(None, '2026-11-30', name, client_id=client)
                store.add_line(bid, item, '10')
                store.issue(bid)
                store.document_bytes(bid, build_pdf(store.customer_document(bid)))
                store.mark_sent(bid)
            store.advance_project(1, 'Proyecto Aprobado')
            store.add_commitment(1, 'Material', 'Abastecimiento', '20')
        finally:
            store.close()

        def assign(assigned):
            owner_headers = {'Authorization': 'Bearer ' + self.owner}
            latest = self.client.post('/v1/call', headers=owner_headers, json={'method': 'projects'})
            owner_headers['If-Match'] = latest.headers['X-SEFEL-Revision']
            response = self.client.post(
                '/v1/call', headers=owner_headers,
                json={'method': 'set_project_assignment', 'args': [1, worker_id, assigned]},
            )
            self.assertEqual(response.status_code, 200)

        assign(True)
        token = self.login(rut, password).json()['token']
        headers = {'Authorization': 'Bearer ' + token}

        def call(method, args=()):
            result = self.client.post('/v1/call', headers=headers,
                                      json={'method': method, 'args': list(args)})
            if 'X-SEFEL-Revision' in result.headers:
                headers['If-Match'] = result.headers['X-SEFEL-Revision']
            return result

        self.assertEqual([row['id'] for row in call('projects').json()], [1])
        for method in ('cost_summary', 'expenses', 'commitments'):
            self.assertEqual(call(method, [1]).status_code, 200, method)
            self.assertEqual(call(method, [2]).status_code, 403, method)
            self.assertEqual(call(method, [999]).status_code, 403, method)
        self.assertEqual(call('active_project_financials').json()['active_projects'], 1)
        expense = ['Material', '2026-11-30', 'Compra de insumos', '5']
        self.assertEqual(call('add_expense', [2, *expense]).status_code, 403)
        prior_cost = decode(call('cost_summary', [1]).json())
        eid = call('add_expense', [1, *expense]).json()
        self.assertIsInstance(eid, int)
        self.assertEqual(next(row for row in call('expenses', [1]).json() if row['id'] == eid)['review_status'], 'pendiente')
        self.assertEqual(decode(call('cost_summary', [1]).json()), prior_cost)
        self.assertEqual(call('void_expense', [2, eid, 'Sin alcance']).status_code, 403)
        self.assertEqual(call('void_expense', [1, eid, 'Corrección terreno']).status_code, 200)
        self.assertEqual(next(row for row in call('expenses', [1]).json() if row['id'] == eid)['review_status'], 'anulado')
        self.assertEqual(call('add_commitment', [2, 'Material', 'Bloqueado', '10']).status_code, 403)
        cid = call('add_commitment', [1, 'Material', 'Compra permitida', '10']).json()
        self.assertIsInstance(cid, int)
        self.assertEqual(call('close_commitment', [2, cid, 'Sin alcance']).status_code, 403)
        self.assertEqual(call('close_commitment', [1, cid, 'Cierre terreno']).status_code, 200)
        self.assertEqual(call('advance_project', [1, 'Proyecto en Ejecución']).status_code, 403)
        self.assertEqual(call('set_allocations', [1, {'Material': '1', 'Mano de obra': '1', 'Equipo': '1', 'Subcontrato': '1'}]).status_code, 403)
        self.assertEqual(call('project_assignments', [1]).status_code, 403)
        self.assertEqual(call('set_project_assignment', [2, worker_id, True]).status_code, 403)
        for method, args in [('budgets', []), ('budget_summaries', []), ('budget', [1]), ('lines', [2]),
                             ('total', [2]), ('customer_document', [1]), ('document_bytes', [2]), ('mark_sent', [1]),
                             ('duplicate_budget', [1, '2026-12-03'])]:
            self.assertEqual(call(method, args).status_code, 403, method)
        for method, args in [('resources', []), ('items', []), ('apus', [])]:
            self.assertEqual(call(method, args).status_code, 200, method)

        owner_headers = {'Authorization': 'Bearer ' + self.owner}
        assignments = self.client.post('/v1/call', headers=owner_headers,
                                       json={'method': 'project_assignments', 'args': [1]}).json()
        self.assertEqual([(a['worker_id'], a['assigned']) for a in assignments], [(worker_id, 1)])
        assignment_ids = self.client.post('/v1/call', headers=owner_headers,
                                          json={'method': 'project_assignment_ids', 'args': [1]}).json()
        self.assertEqual(assignment_ids, [worker_id])

        assign(False)

        self.assertEqual(call('projects').json(), [])
        self.assertEqual(call('cost_summary', [1]).status_code, 403)
        self.assertEqual(call('expenses', [1]).status_code, 403)
        self.assertEqual(call('commitments', [1]).status_code, 403)
        self.assertEqual(call('add_expense', [1, *expense]).status_code, 403)
        self.assertEqual(call('add_commitment', [1, 'Material', 'Revocado', '10']).status_code, 403)
        assignments_after = self.client.post('/v1/call', headers=owner_headers,
                                             json={'method': 'project_assignments', 'args': [1]}).json()
        self.assertEqual([(a['worker_id'], a['assigned']) for a in assignments_after], [(worker_id, 0)])

    def test_private_initialization_binds_owner_identity(self):
        path = Path(self.tmp.name) / 'fresh-installation.sqlite3'
        store = Store(path)
        try:
            store.initialize_owner('propietario', 'clave-ficticia-propietario',
                                   rut_value='12.345.678-5', full_name='Propietario de prueba')
            store.login('123456785', 'clave-ficticia-propietario')
            self.assertEqual(store.role(), 'Administrador principal')
            self.assertEqual(len(store.accounts()), 1)
            self.assertEqual(store.worker_records(), [])
            with self.assertRaises(ValueError):
                store.authorize_worker('12345678-5')
        finally:
            store.close()

    def rpc(self, token, method, *args, write=False):
        headers = {'Authorization': 'Bearer ' + token}
        if write:
            revision = self.rpc(token, 'worker_records')
            self.assertEqual(revision.status_code, 200, revision.text)
            headers['If-Match'] = revision.headers['X-SEFEL-Revision']
        return self.client.post('/v1/call', headers=headers, json={'method': method, 'args': args})

    def submit(self, invitation, rut='12.345.678-5'):
        return self.client.post('/v1/register', json={
            'rut': rut, 'invitation': invitation, 'first_name': 'Persona',
            'last_name': 'De Prueba', 'email': 'persona@example.test',
            'password': 'clave-ficticia-trabajador',
        })

    def test_registration_and_durable_session_revocation(self):
        self.assertEqual(normalize_rut('12.345.678-5'), '12345678-5')
        self.assertEqual(normalize_rut('6-k'), '6-K')
        self.assertEqual(self.rpc(self.owner, 'role').json(), 'Administrador principal')
        self.assertEqual(self.rpc(self.owner, 'resources').status_code, 200)
        self.assertEqual(self.rpc(self.owner, 'block_account', 'propietario', write=True).status_code, 422)
        self.assertEqual(self.rpc(self.owner, 'create_account', 'directo', 'clave-ficticia-directa',
                                  'Cargo Mayor', write=True).status_code, 403)
        generic = self.submit('x' * 43)
        self.assertEqual(generic.status_code, 202)
        self.assertEqual(self.rpc(self.owner, 'worker_records').json(), [])
        self.assertEqual(self.submit('x' * 43, '12.345.678-9').status_code, 422)

        invitation = self.rpc(self.owner, 'authorize_worker', '123456785', write=True).json()['invitation']
        self.assertEqual(self.submit(invitation).json(), generic.json())
        self.assertEqual(self.submit(invitation).json(), generic.json())
        rows = self.rpc(self.owner, 'worker_records').json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['state'], 'pending')
        self.assertNotIn('password_digest', rows[0])
        worker_id = rows[0]['id']
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 401)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'approve',
                                  'Administrador principal', write=True).status_code, 422)
        result = self.rpc(self.owner, 'review_worker', worker_id, 'approve', 'Jefe de Terreno', write=True)
        self.assertEqual(result.status_code, 200, result.text)
        worker = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(worker, 'worker_records').status_code, 403)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'disable', write=True).status_code, 200)
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'enable', write=True).status_code, 200)
        self.assertEqual(self.rpc(worker, 'role').status_code, 401)
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 200)

    def test_open_registration_validates_and_lists_a_new_request(self):
        fields = {
            'rut': '22.217.165-2', 'first_name': 'Ana María', 'last_name': 'Muñoz',
            'email': 'ana.munoz+obra@example.cl', 'password': 'clave-ficticia-trabajador',
        }
        for field, value in (
            ('rut', '222171652'), ('rut', '22217165-9'), ('first_name', 'A'),
            ('last_name', '123'), ('first_name', 'A' * 101), ('email', 'ana@example'),
            ('email', 'ana@@example.cl'), ('email', 'ana@example.12'),
        ):
            with self.subTest(field=field, value=value):
                response = self.client.post('/v1/register', json={**fields, field: value})
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.rpc(self.owner, 'worker_records').json(), [])
        response = self.client.post('/v1/register', json=fields)
        self.assertEqual(response.status_code, 202, response.text)
        rows = self.rpc(self.owner, 'worker_records').json()
        self.assertEqual([(row['rut'], row['state']) for row in rows], [('22217165-2', 'pending')])

    def test_revoke_and_reject(self):
        invite = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        row = self.rpc(self.owner, 'worker_records').json()[0]
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'revoke', write=True).status_code, 200)
        self.assertEqual(self.submit(invite).status_code, 202)
        self.assertEqual(self.rpc(self.owner, 'worker_records').json()[0]['state'], 'revoked')
        replacement = self.rpc(self.owner, 'authorize_worker', '12.345.678-5', write=True).json()['invitation']
        self.submit(replacement)
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'reject', write=True).status_code, 200)
        self.assertEqual(self.login('12345678-5', 'clave-ficticia-trabajador').status_code, 401)

    def test_parallel_submission_and_owner_recovery(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(lambda value: self.submit(invitation, value).status_code,
                                  ['12.345.678-5', '12345678-5']))
        self.assertEqual(codes, [202, 202])
        rows = self.rpc(self.owner, 'worker_records').json()
        self.assertEqual([(row['rut'], row['state']) for row in rows], [('12345678-5', 'pending')])
        self.assertEqual(len(self.rpc(self.owner, 'accounts').json()), 1)
        store = self.factory()
        try:
            store.recover_installation_owner('clave-ficticia-propietario-nueva')
        finally:
            store.close()
        self.assertEqual(self.rpc(self.owner, 'role').status_code, 401)
        self.assertEqual(self.login('propietario', 'clave-ficticia-propietario').status_code, 401)
        self.assertEqual(self.login('propietario', 'clave-ficticia-propietario-nueva').status_code, 200)

    def test_only_owner_assigns_technical_profile(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12345678-5', write=True).json()['invitation']
        self.submit(invitation)
        row = self.rpc(self.owner, 'worker_records').json()[0]
        self.assertEqual(self.rpc(self.owner, 'review_worker', row['id'], 'approve',
                                  'Administrador', write=True).status_code, 200)
        tech = self.login('12345678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(tech, 'resources').status_code, 403)
        self.assertEqual(self.rpc(tech, 'block_account', 'propietario', write=True).status_code, 422)
        second = self.rpc(tech, 'authorize_worker', '6-K', write=True).json()['invitation']
        self.submit(second, '6-k')
        target = self.rpc(tech, 'worker_records').json()[0]
        self.assertEqual(self.rpc(tech, 'review_worker', target['id'], 'approve',
                                  'Administrador', write=True).status_code, 422)
        self.assertEqual(self.rpc(tech, 'review_worker', target['id'], 'approve',
                                  'Jefe de Terreno', write=True).status_code, 200)

    def test_account_lock_changes_follow_the_privilege_hierarchy(self):
        introduced = {}
        for rut, role in (('12.345.678-5', 'Administrador'), ('6-K', 'Administrador'),
                          ('11.111.111-1', 'Jefe de Terreno')):
            invitation = self.rpc(self.owner, 'authorize_worker', rut, write=True).json()['invitation']
            self.assertEqual(self.submit(invitation, rut).status_code, 202)
            record = self.rpc(self.owner, 'worker_records').json()[0]
            approval = self.rpc(self.owner, 'review_worker', record['id'], 'approve', role, write=True)
            self.assertEqual(approval.status_code, 200)
            introduced[rut] = approval.json()['account']

        tech = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        peer = introduced['6-K']
        terrain = introduced['11.111.111-1']
        self.assertEqual(self.rpc(self.owner, 'block_account', peer, write=True).status_code, 200)
        for account in (peer, 'propietario'):
            with self.subTest(account=account):
                self.assertEqual(self.rpc(tech, 'unblock_account', account, write=True).status_code, 403)
        accounts = {row['name']: row for row in self.rpc(self.owner, 'accounts').json()}
        self.assertGreater(accounts[peer]['locked_until'], 0)
        self.assertEqual(self.rpc(self.owner, 'unblock_account', peer, write=True).status_code, 200)
        self.assertEqual(self.login('6-K', 'clave-ficticia-trabajador').status_code, 200)

        self.assertEqual(self.rpc(tech, 'block_account', terrain, write=True).status_code, 200)
        self.assertEqual(self.rpc(tech, 'unblock_account', terrain, write=True).status_code, 200)
        self.assertEqual(self.login('11.111.111-1', 'clave-ficticia-trabajador').status_code, 200)

    def test_authenticated_session_revocation_on_role_change_disable_and_revoke_sessions(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12.345.678-5', write=True).json()['invitation']
        self.submit(invitation)
        worker_id = self.rpc(self.owner, 'worker_records').json()[0]['id']
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'approve',
                                  'Cargo Mayor', write=True).status_code, 200)

        token1 = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(token1, 'role').json(), 'Cargo Mayor')
        self.assertEqual(self.rpc(token1, 'resources').status_code, 200)

        # Revocación explícita de sesiones de un usuario ya autenticado
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'revoke_sessions', write=True).status_code, 200)
        self.assertEqual(self.rpc(token1, 'role').status_code, 401)
        self.assertEqual(self.rpc(token1, 'resources').status_code, 401)

        # Nuevo inicio de sesión válido y cambio de rol inmediato
        token2 = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(token2, 'role').json(), 'Cargo Mayor')
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'role',
                                  'Jefe de Terreno', write=True).status_code, 200)
        self.assertEqual(self.rpc(token2, 'role').status_code, 401)

        token3 = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        self.assertEqual(self.rpc(token3, 'role').json(), 'Jefe de Terreno')
        rev = self.rpc(token3, 'revision').headers['X-SEFEL-Revision']
        resp = self.client.post(
            '/v1/call',
            headers={'Authorization': 'Bearer ' + token3, 'If-Match': rev},
            json={'method': 'save_resource', 'args': [None, 'Arena', 'Material', 'm3', '100']},
        )
        self.assertEqual(resp.status_code, 403)

        # Deshabilitación inmediata de sesión ya autenticada
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'disable', write=True).status_code, 200)
        self.assertEqual(self.rpc(token3, 'role').status_code, 401)
        self.assertEqual(self.login('12.345.678-5', 'clave-ficticia-trabajador').status_code, 401)

    def test_owner_session_policy_and_remote_session_revocation(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12.345.678-5', write=True).json()['invitation']
        self.submit(invitation)
        worker_id = self.rpc(self.owner, 'worker_records').json()[0]['id']
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'approve',
                                  'Cargo Mayor', write=True).status_code, 200)
        worker_token = self.client.post(
            '/v1/login',
            json={'name': '12.345.678-5', 'password': 'clave-ficticia-trabajador'},
            headers={'X-SEFEL-Device': 'Notebook-Obra'},
        ).json()['token']

        # Solo el propietario configura la política de inactividad (300..1800s)
        self.assertEqual(self.rpc(worker_token, 'session_policy').json()['idle_seconds'], 900)
        rev_w = self.rpc(worker_token, 'revision').headers['X-SEFEL-Revision']
        self.assertEqual(self.client.post('/v1/call', headers={'Authorization': 'Bearer ' + worker_token, 'If-Match': rev_w},
                                          json={'method': 'set_session_policy', 'args': [600]}).status_code, 403)
        self.assertEqual(self.rpc(self.owner, 'set_session_policy', 120, write=True).status_code, 422)
        self.assertEqual(self.rpc(self.owner, 'set_session_policy', 600, write=True).status_code, 200)
        self.assertEqual(self.rpc(self.owner, 'session_policy').json()['idle_seconds'], 600)

        # Administración de sesiones activas y revocación remota sin exponer tokens
        sessions = self.rpc(self.owner, 'active_sessions').json()
        target = next(s for s in sessions if s['device'] == 'Notebook-Obra')
        self.assertEqual(len(target['session_id']), 12)
        self.assertEqual(self.rpc(self.owner, 'revoke_session', target['session_id'], write=True).status_code, 200)
        self.assertEqual(self.rpc(worker_token, 'role').status_code, 401)

    def test_session_validity_is_required_after_opening_the_store(self):
        cases = (('inactividad', True), ('inactividad', False), ('revocada', True), ('revocada', False))
        for index, (condition, activity) in enumerate(cases):
            with self.subTest(condition=condition, activity=activity):
                state_path = Path(self.tmp.name) / f'validation-{index}.sqlite3'
                current = 1_000.0
                waiting = False

                def store_factory():
                    nonlocal current
                    if waiting:
                        if condition == 'inactividad':
                            current = deadline
                        else:
                            with state_connection(state_path) as state:
                                state.execute('DELETE FROM sessions')
                    return self.factory()

                app = create_app(self.path, state_path, store_factory=store_factory, clock=lambda: current)
                with TestClient(app, base_url='http://localhost') as client:
                    login = client.post('/v1/login', json={
                        'name': 'propietario', 'password': 'clave-ficticia-propietario',
                    })
                    self.assertEqual(login.status_code, 200)
                    headers = {'Authorization': 'Bearer ' + login.json()['token']}
                    with state_connection(state_path) as state:
                        before = state.execute('SELECT expires,last_activity FROM sessions').fetchall()
                    deadline = before[0][0]
                    current = deadline - 1
                    if activity:
                        headers['X-SEFEL-User-Activity'] = '1'
                    waiting = True
                    response = client.post('/v1/call', headers=headers, json={'method': 'role'})
                    self.assertEqual(response.status_code, 401)
                    with state_connection(state_path) as state:
                        after = state.execute('SELECT expires,last_activity FROM sessions').fetchall()
                    self.assertEqual(after, before if condition == 'inactividad' else [])

    def test_session_inventory_excludes_logically_revoked_sessions(self):
        invitation = self.rpc(self.owner, 'authorize_worker', '12.345.678-5', write=True).json()['invitation']
        self.submit(invitation)
        worker_id = self.rpc(self.owner, 'worker_records').json()[0]['id']
        accepted = self.rpc(self.owner, 'review_worker', worker_id, 'approve', 'Cargo Mayor', write=True)
        self.assertEqual(accepted.status_code, 200)
        account = accepted.json()['account']

        def check_inventory(expected):
            sessions = self.rpc(self.owner, 'active_sessions')
            metrics = self.rpc(self.owner, 'system_metrics')
            self.assertEqual(sessions.status_code, 200)
            self.assertEqual(metrics.status_code, 200)
            self.assertEqual({row['account'] for row in sessions.json()}, expected)
            self.assertEqual(metrics.json()['sessions']['active_sessions'], len(expected))

        token = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        check_inventory({'propietario', account})
        # A durable identity change can occur in another service or console.
        with closing(self.factory()) as store:
            store.actor = 'propietario'
            store.review_worker(worker_id, 'revoke_sessions')
        self.assertEqual(self.rpc(token, 'role').status_code, 401)
        check_inventory({'propietario'})

        fresh = self.login('12.345.678-5', 'clave-ficticia-trabajador').json()['token']
        check_inventory({'propietario', account})
        self.assertEqual(self.rpc(self.owner, 'review_worker', worker_id, 'disable', write=True).status_code, 200)
        self.assertEqual(self.rpc(fresh, 'role').status_code, 401)
        check_inventory({'propietario'})


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaWorkerTests(WorkerTests):
    def make_app(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_workers_' + token
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                               password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'workers', token)

        root = Path(self.tmp.name)
        migrate(self.path, config, root / 'migration.json')
        self.factory = lambda: MariaStore(config, root / 'cache')
        return create_app(self.path, root / 'sessions.sqlite3', store_factory=self.factory)

if __name__ == '__main__':
    unittest.main()
