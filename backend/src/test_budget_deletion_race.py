import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from test_budget_concurrency import BudgetConcurrencyCases


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class BudgetDeletionRaceTests(unittest.TestCase):
    maria = True
    setUp = BudgetConcurrencyCases.setUp
    read = BudgetConcurrencyCases.read
    rpc = BudgetConcurrencyCases.rpc
    write_current = BudgetConcurrencyCases.write_current

    def test_line_and_deletion_cannot_both_commit_from_same_revision(self):
        created = self.write_current('save_resource', code='', name='Recurso',
                                     category='Material', unit='kg', price='1')
        self.assertEqual(created.status_code, 200, created.text)
        resource = created.json()
        created = self.write_current('save_item', code='', name='Partida', description='Prueba', unit='m')
        self.assertEqual(created.status_code, 200, created.text)
        item = created.json()
        linked = self.write_current('set_component', iid=item, rid=resource, consumption='1')
        self.assertEqual(linked.status_code, 200, linked.text)
        revision = self.read(0).headers['X-SEFEL-Revision']
        barrier = Barrier(2, timeout=10)

        def submit(index):
            barrier.wait()
            if index == 0:
                return self.rpc(0, 'delete_draft_budget', [self.bid], revision)
            return self.rpc(1, 'add_line', [self.bid, item, '1'], revision)

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit, (0, 1)))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409],
                         [response.text for response in responses])
        if responses[1].status_code == 200:
            current = self.read(0).headers['X-SEFEL-Revision']
            rejected = self.rpc(0, 'delete_draft_budget', [self.bid], current)
            self.assertEqual(rejected.status_code, 422)
            self.assertEqual(len(self.rpc(0, 'lines', [self.bid], current).json()), 1)
        else:
            missing = self.rpc(0, 'budget', [self.bid], revision)
            self.assertEqual(missing.status_code, 422)


if __name__ == '__main__':
    unittest.main()
