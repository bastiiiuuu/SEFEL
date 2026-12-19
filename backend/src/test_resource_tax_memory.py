import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import Store


class ResourceTaxMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite3')
        with patch('core.ITERATIONS', 1000):
            self.store.create_admin('owner', 'test-password-2026')
        self.store.login('owner', 'test-password-2026')
        with self.store.db:
            self.store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'owner')")
        self.store.seed_demo()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_remembers_explicit_classification_without_changing_issued_quote(self):
        s = self.store
        item = s.items()[0]['id']
        first = s.save_budget('TAX-A', '2026-12-19', 'Obra', 'Cliente')
        s.add_line(first, item, '1')
        components = s.budget_tax_components(first)
        self.assertTrue(components)
        self.assertTrue(all(x['tax_treatment'] is None for x in components))
        for i, resource in enumerate(components):
            s.set_budget_component_tax(first, resource['id'], 'creditable_included' if i == 0 else 'full_cost')
        labour = next((x for x in components if x['category'] == 'Mano de obra'), None)
        if labour:
            s.set_budget_component_category(first, labour['id'], 'Ingeniería')
        s.set_budget_sale_pricing(first, '119000', '0')
        pricing = s.budget_classified_sale_pricing(first)
        self.assertEqual((pricing['gross_total'], pricing['net'], pricing['vat']), ('119000.00', '100000.00', '19000.00'))
        s.issue_classified(first)
        issued = s.budget_sale_pricing(first)

        second = s.save_budget('TAX-B', '2026-12-19', 'Obra nueva', 'Cliente')
        s.add_line(second, item, '1')
        remembered = s.budget_tax_components(second)
        self.assertEqual([x['tax_treatment'] for x in remembered],
                         ['creditable_included'] + ['full_cost'] * (len(remembered) - 1))
        if labour:
            self.assertEqual(next(x for x in remembered if x['id'] == labour['id'])['cost_category'], 'Ingeniería')
        self.assertIsNotNone(s.budget_classified_sale_pricing(second))
        s.set_budget_component_tax(second, components[0]['id'], 'full_cost')
        self.assertEqual(s.budget_sale_pricing(first), issued)

    def test_remembered_treatment_survives_restart_and_category_change_clears_it(self):
        s = self.store
        item = s.items()[0]['id']
        bid = s.save_budget('TAX-C', '2026-12-19', 'Obra', 'Cliente')
        s.add_line(bid, item, '1')
        resource = s.budget_tax_components(bid)[0]
        s.set_budget_component_tax(bid, resource['id'], 'creditable_included')
        path = s.path
        s.close()
        self.store = s = Store(path)
        s.login('owner', 'test-password-2026')
        self.assertEqual(s.db.execute('SELECT tax_treatment FROM resources WHERE id=?', (resource['id'],)).fetchone()['tax_treatment'], 'creditable_included')
        full = next(x for x in s.resources() if x['id'] == resource['id'])
        replacement = 'Herramienta' if full['category'] != 'Herramienta' else 'Material'
        s.save_resource(full['code'], full['name'], replacement, full['unit'], full['price'], rid=full['id'])
        self.assertIsNone(s.db.execute('SELECT tax_treatment FROM resources WHERE id=?', (resource['id'],)).fetchone()['tax_treatment'])

