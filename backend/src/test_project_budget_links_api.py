import unittest
from contextlib import closing

from core import Store
import test_api


class ProjectBudgetLinksApiTests(unittest.TestCase):
    setUp = test_api.APITests.setUp
    tearDown = test_api.APITests.tearDown
    login = test_api.APITests.login
    call = test_api.APITests.call

    def test_terrain_reads_only_issued_items_of_assigned_projects(self):
        with closing(Store(self.path)) as store:
            store.actor = 'manager'
            with store.db:
                store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) "
                                 "SELECT 'terrain',salt,digest,iterations,'Jefe de Terreno' FROM users WHERE name='manager'")
            iid = store.items()[0]['id']
            bid = store.save_budget('TERRAIN-API', '2026-12-16', 'Obra asignada', 'Cliente')
            store.add_line(bid, iid, '2.5')
            store.issue(bid)
            store.document_bytes(bid, b'%PDF-fixture')
            store.mark_sent(bid)
            pid = store.budget_project(bid)['id']
            draft = store.save_budget('TERRAIN-DRAFT', '2026-12-16', 'Adición', 'Cliente')
            store.link_project_budget(pid, draft)
            store.add_line(draft, iid, '1')
            private = store.save_budget('TERRAIN-PRIVATE', '2026-12-16', 'Obra ajena', 'Cliente')
            store.add_line(private, iid, '1')
            store.issue(private)
            store.document_bytes(private, b'%PDF-fixture')
            store.mark_sent(private)
            private_pid = store.budget_project(private)['id']
            with store.db:
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'terrain'))
        terrain = self.login('terrain').copy()
        result = self.call('project_budget_items', pid, bid, headers=terrain)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(set(result.json()['lines'][0]), {'line_id', 'code', 'name', 'unit', 'quantity'})
        self.assertEqual(result.json()['lines'][0]['quantity'], '2.5')
        self.assertEqual(self.call('project_budget_items', pid, draft, headers=terrain).status_code, 403)
        self.assertEqual(self.call('project_budget_items', pid, private, headers=terrain).status_code, 403)
        self.assertEqual(self.call('project_budget_items', private_pid, private, headers=terrain).status_code, 403)
        self.assertEqual(self.call('project_budget_items', 2**63, bid, headers=terrain).status_code, 422)
        self.assertEqual(self.call('project_budget_items', pid, True, headers=terrain).status_code, 422)
        self.assertEqual(self.call('budget_sale_pricing', bid, headers=terrain).status_code, 403)

    def test_link_draft_to_project_with_draft_base_preserves_financial_block(self):
        manager = self.headers.copy()
        pid = self.call('create_project', 'Obra independiente', headers=manager).json()
        base = self.call('save_budget', 'BASE-DRAFT', '2026-12-16', 'Obra independiente', 'Cliente', headers=manager).json()
        extra = self.call('save_budget', 'EXTRA-DRAFT', '2026-12-16', 'Ampliación', 'Cliente', headers=manager).json()
        self.assertEqual(self.call('assign_project_budget', pid, base, headers=manager).status_code, 200)
        before = self.call('cost_summary', pid, headers=manager)
        self.assertEqual(before.status_code, 200, before.text)
        revision = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('save_contact', 'Cliente', 'CLI-REV', 'Cliente', headers=manager).status_code, 200)
        payload = {'method': 'link_project_budget', 'args': [pid, extra], 'kwargs': {}}
        stale = self.client.post('/v1/call', json=payload, headers={**manager, 'If-Match': revision})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.call('project_budget_links', pid, headers=manager).json(), [])
        result = self.call('link_project_budget', pid, extra, headers=manager)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertFalse(result.json()['financial_effect'])
        self.assertEqual(self.call('cost_summary', pid, headers=manager).json(), before.json())
        project = next(row for row in self.call('projects', headers=manager).json() if row['id'] == pid)
        self.assertEqual((project['budget_id'], project['state']), (base, 'En elaboración'))
        self.assertEqual(self.call('budget_project', extra, headers=manager).json()['id'], pid)

    def test_project_can_precede_budget_and_send_without_duplicate_project(self):
        manager = self.headers.copy()
        created = self.call('create_project', 'Obra independiente', headers=manager)
        self.assertEqual(created.status_code, 200, created.text)
        pid = created.json()
        project = next(row for row in self.call('projects', headers=manager).json() if row['id'] == pid)
        self.assertIsNone(project['budget_id'])
        self.assertEqual(project['state'], 'Sin presupuesto')
        budget = self.call('save_budget', 'PRE-NEW', '2026-12-15', 'Obra independiente', 'Cliente', headers=manager)
        self.assertEqual(budget.status_code, 200, budget.text)
        bid = budget.json()
        assigned = self.call('assign_project_budget', pid, bid, headers=manager)
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(self.call('budget_project', bid, headers=manager).json()['id'], pid)
        snapshots = [self.call(method, bid, headers=manager) for method in ('budget', 'lines', 'total')]
        revisions = [result.headers.get('X-SEFEL-Budget-Revision') for result in snapshots]
        self.assertTrue(revisions[0])
        self.assertEqual(revisions, [revisions[0]] * 3)
        items = self.call('items', headers=manager).json()
        self.assertEqual(self.call('add_line', bid, items[0]['id'], '2', headers=manager).status_code, 200)
        stale = self.client.post('/v1/call', json={'method': 'add_line', 'args': [bid, items[0]['id'], '3'], 'kwargs': {}},
                                 headers={**manager, 'If-Match': revisions[0]})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(str(self.call('lines', bid, headers=manager).json()[0]['quantity']), '2')
        tax = self.call('budget_tax_components', bid, headers=manager)
        for component in tax.json():
            current = self.call('budget_tax_components', bid, headers=manager)
            response = self.client.post('/v1/call', headers={**manager, 'If-Match': current.headers['X-SEFEL-Budget-Revision']},
                json={'method': 'set_budget_component_tax', 'args': [bid, component['id'], 'full_cost']})
            self.assertEqual(response.status_code, 200, response.text)
        issued = self.call('issue', bid, headers=manager)
        self.assertEqual(issued.status_code, 200, issued.text)
        pdf = self.call('document_bytes', bid, headers=manager)
        self.assertEqual(pdf.status_code, 200, pdf.text)
        sent = self.call('mark_sent', bid, headers=manager)
        self.assertEqual(sent.status_code, 200, sent.text)
        projects = [row for row in self.call('projects', headers=manager).json() if row['budget_id'] == bid]
        self.assertEqual(len(projects), 1)
        self.assertEqual((projects[0]['id'], projects[0]['state']), (pid, 'Enviado a cliente'))

    def test_link_requires_current_revision_and_commercial_permission(self):
        store = Store(self.path)
        try:
            store.actor = 'manager'
            base = store.save_budget('BASE-LINK', '2026-12-15', 'Obra base', 'Cliente')
            store.add_line(base, store.items()[0]['id'], '1')
            store.issue(base)
            store.document_bytes(base, b'%PDF-base')
            store.mark_sent(base)
            pid = next(p['id'] for p in store.projects() if p['budget_id'] == base)
            additional = store.save_budget('ADD-LINK', '2026-12-15', 'Ampliación', 'Cliente')
        finally:
            store.close()
        manager = self.headers.copy()
        stale = self.call('role', headers=manager).headers['X-SEFEL-Revision']
        self.assertEqual(self.call('save_contact', 'Cliente', 'CLI-NEW', 'Cliente nuevo', headers=manager).status_code, 200)
        payload = {'method': 'link_project_budget', 'args': [pid, additional], 'kwargs': {}}
        result = self.client.post('/v1/call', json=payload, headers={**manager, 'If-Match': stale})
        self.assertEqual(result.status_code, 409)
        result = self.call('link_project_budget', pid, additional, headers=manager)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertFalse(result.json()['financial_effect'])
        self.assertEqual(self.call('project_budget_links', pid, headers=manager).json()[0]['id'], additional)
        self.assertEqual(self.call('budget_project', base, headers=manager).json()['id'], pid)
        self.assertEqual(self.call('budget_project', additional, headers=manager).json()['id'], pid)
        admin = self.login('admin').copy()
        self.assertEqual(self.call('link_project_budget', pid, additional, headers=admin).status_code, 403)
        self.assertEqual(self.call('budget_project', additional, headers=admin).status_code, 403)
