"""Acceptance boundaries for monetary precision and staging."""
import secrets
import sys
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from core import Store, amount, rounded

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from staging_backend import seed


class StabilizationTests(unittest.TestCase):
    def test_decimal_input_boundaries_and_half_up(self):
        for scale in (4, 6):
            for value in ('0', '1000000000', '0.' + '0' * (scale - 1) + '1'):
                self.assertEqual(amount(value, scale=scale), Decimal(value))
            for value in ('1000000000.0001', '-1', 'NaN', 'Infinity', '0.' + '0' * scale + '1'):
                with self.subTest(scale=scale, value=value), self.assertRaises(ValueError):
                    amount(value, scale=scale)
            with self.assertRaises(ValueError): amount('0', positive=True, scale=scale)
        self.assertEqual(rounded(Decimal('1.005')), Decimal('1.01'))
        self.assertEqual(rounded(Decimal('0.49') * 100), Decimal('49.00'))

    def test_staging_roles_reports_and_issued_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, closing(Store(Path(directory) / 'test.sqlite3')) as store:
            passwords = {name: secrets.token_urlsafe(30) for name in
                         ('staging_admin', 'staging_owner', 'staging_site')}
            ids = seed(store, passwords)
            bid, iid = ids['budget_id'], ids['item_id']
            self.assertEqual(len(store.resources()), 3)
            self.assertEqual(len(store.items()), 1)
            apu = store.apus()[0]['id']
            self.assertEqual(store.apu_template_cost(apu), 22000)
            self.assertEqual(store.apu_cost(iid), 22000)
            self.assertEqual(store.total(bid), 55000)
            self.assertEqual(Decimal(store.budget_summaries()[0]['total']), 55000)
            store.issue(bid)
            from documents import build_pdf
            pdf = build_pdf(store.customer_document(bid))
            store.document_bytes(bid, pdf)
            steel = next(row for row in store.resources() if row['name'] == 'Acero')
            store.save_resource(steel['code'], steel['name'], steel['category'], steel['unit'], '3000', rid=steel['id'])
            self.assertEqual(store.apu_cost(iid), 27000)
            self.assertEqual(store.total(bid), 55000)
            self.assertEqual(store.document_bytes(bid), pdf)
            store.login('staging_site', passwords['staging_site'])
            self.assertEqual(store.role(), 'Jefe de Terreno')
            self.assertEqual(len(store.resources()), 3)
            with self.assertRaises(PermissionError): store.save_apu(None, 'No permitido', 'm²')
            store.login('staging_admin', passwords['staging_admin'])
            self.assertEqual(len(store.accounts()), 3)
            with self.assertRaises(PermissionError): store.resources()

    def test_components_accumulate_before_subtotal_rounding(self):
        with tempfile.TemporaryDirectory() as directory, closing(Store(Path(directory) / 'test.sqlite3')) as store:
            passwords = {name: secrets.token_urlsafe(30) for name in
                         ('staging_admin', 'staging_owner', 'staging_site')}
            seed(store, passwords)
            rid = store.save_resource(None, 'Recurso pequeño', 'Material', 'un', '0.0049')
            iid = store.save_item(None, 'Partida pequeña', 'Prueba de precisión', 'un')
            store.set_component(iid, rid, '1.000001')
            aid = store.item_apus(iid)[0]['id']
            store.link_apu(iid, aid, '1.000001')
            bid = store.save_budget(None, '2026-11-28', 'Precisión', 'Cliente')
            store.add_line(bid, iid, '100')
            exact = Decimal('0.0049') * Decimal('1.000001') ** 2 * 100
            self.assertEqual(rounded(exact), Decimal('0.49'))
            self.assertEqual(store.total(bid), Decimal('0.49'))
            self.assertEqual(Decimal(store.budget_summaries()[0]['total']), Decimal('0.49'))
            store.issue(bid)
            self.assertEqual(store.lines(bid)[0]['subtotal'], '0.49')

    def test_historic_lines_retain_their_saved_cost_until_explicit_edit(self):
        with tempfile.TemporaryDirectory() as directory, closing(Store(Path(directory) / 'test.sqlite3')) as store:
            ids = seed(store, {name: secrets.token_urlsafe(30) for name in
                               ('staging_admin', 'staging_owner', 'staging_site')})
            iid = ids['item_id']
            for frozen in (True, False):
                bid = store.save_budget(None, '2026-11-28', 'Presupuesto histórico', 'Cliente')
                store.add_line(bid, iid, '2.5')
                with store.db:
                    store.db.execute("UPDATE budget_lines SET unit_price='0.01' WHERE budget_id=?", (bid,))
                if frozen:
                    store.issue(bid)
                    old_pdf = b'%PDF-historical'
                    store.document_bytes(bid, old_pdf)
                    self.assertEqual(store.document_bytes(bid), old_pdf)
                self.assertEqual(store.lines(bid)[0]['subtotal'], '0.03')
                if not frozen:
                    store.add_line(bid, iid, '2.5')
                    self.assertEqual(store.total(bid), Decimal('55000.00'))


if __name__ == '__main__':
    unittest.main()
