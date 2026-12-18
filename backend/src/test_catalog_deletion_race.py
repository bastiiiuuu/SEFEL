import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from test_budget_concurrency import BudgetConcurrencyCases


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class CatalogDeletionRaceTests(unittest.TestCase):
    maria = True
    setUp = BudgetConcurrencyCases.setUp
    read = BudgetConcurrencyCases.read
    rpc = BudgetConcurrencyCases.rpc
    write_current = BudgetConcurrencyCases.write_current

    def test_reference_and_removal_cannot_both_commit_from_same_revision(self):
        created = self.write_current('save_resource', code='', name='Recurso',
                                     category='Material', unit='kg', price='1')
        self.assertEqual(created.status_code, 200, created.text)
        resource = created.json()
        created = self.write_current('save_apu', code='', name='APU', unit='m')
        self.assertEqual(created.status_code, 200, created.text)
        apu = created.json()
        revision = self.read(0, 'resources').headers['X-SEFEL-Revision']
        barrier = Barrier(2, timeout=10)

        def submit(index):
            barrier.wait()
            if index == 0:
                return self.rpc(0, 'remove_catalog_record', ['resources', resource], revision)
            return self.rpc(1, 'set_apu_component', [apu, resource, '1'], revision)

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit, (0, 1)))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409],
                         [response.text for response in responses])
        if responses[1].status_code == 200:
            current = self.read(0, 'resources').headers['X-SEFEL-Revision']
            removed = self.rpc(0, 'remove_catalog_record', ['resources', resource], current)
            self.assertEqual(removed.status_code, 200, removed.text)
            self.assertEqual(removed.json(), {'deleted': False, 'deactivated': True})
            parts = self.rpc(0, 'apu_breakdown', [apu], current).json()
            self.assertEqual(len(parts), 1)
            self.assertEqual(parts[0]['id'], resource)
        else:
            self.assertNotIn(resource, [row['id'] for row in self.read(0, 'resources').json()])


if __name__ == '__main__':
    unittest.main()
