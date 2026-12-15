import unittest

from core import Store
import test_api


class ProjectBudgetLinksApiTests(unittest.TestCase):
    setUp = test_api.APITests.setUp
    tearDown = test_api.APITests.tearDown
    login = test_api.APITests.login
    call = test_api.APITests.call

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
