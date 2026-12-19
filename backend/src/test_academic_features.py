import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from business_rules import rut, MONEY, iso_date
from core import Store, CATEGORIES, PROJECT_STATES


class AcademicTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'academic.sqlite3'
        self.store = Store(self.path)
        with self.store.db:
            for name, role in [('owner', 'Cargo Mayor'), ('site', 'Jefe de Terreno'), ('admin', 'Administrador')]:
                self.store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,1000,?)', (name,b'0',b'0',role))
            self.store.db.execute('INSERT INTO installation_owner(id,account) VALUES(1,?)', ('owner',))
        self.store.actor = 'owner'

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def sample(self):
        resource = self.store.save_resource('', 'Material', 'Material', 'kg', '1.235')
        apu = self.store.save_apu('', 'Muro', 'm²')
        self.store.set_apu_component(apu, resource, '2')
        item = self.store.save_item('', 'Partida', 'Descripción', 'm²', create_apu=False)
        self.store.link_apu(item, apu)
        return resource, apu, item

    def project(self):
        _, _, item = self.sample()
        bid = self.store.save_budget('', '2026-11-26', 'Obra', 'Cliente')
        self.store.add_line(bid, item, '10')
        self.store.issue(bid)
        self.store.document_bytes(bid, b'%PDF-canonical')
        self.store.mark_sent(bid)
        pid=self.store.projects()[0]['id']
        self.store.advance_project(pid,PROJECT_STATES[1])
        return bid,pid

    def test_reuse_many_apus_and_snapshot_independence(self):
        resource, apu, first = self.sample()
        second = self.store.save_item('', 'Otra partida', 'Descripción', 'm²', create_apu=False)
        self.store.link_apu(second, apu, '2')
        extra = self.store.save_apu('', 'Terminación', 'm²')
        self.store.set_apu_component(extra, resource, '1')
        self.store.link_apu(first, extra)
        self.assertEqual(len(self.store.apu_items(apu)), 2)
        self.assertEqual(len(self.store.item_apus(first)), 2)
        self.assertEqual(self.store.apu_cost(first), Decimal('3.705'))
        self.assertEqual(self.store.apu_cost(second), Decimal('4.94'))
        self.store.link_apu(first, apu)
        self.assertEqual(len(self.store.item_apus(first)), 2)
        budget = self.store.save_budget('', '2026-11-26', 'Obra', 'Cliente')
        self.store.add_line(budget, first, '2.5')
        self.store.issue(budget)
        old = self.store.customer_document(budget)
        self.store.set_apu_component(apu, resource, '10')
        self.store.unlink_apu(first, extra)
        self.assertEqual(self.store.customer_document(budget), old)
        self.assertEqual(self.store.total(budget), Decimal('9.26'))
        self.store.close()
        self.store = Store(self.path)
        self.store.actor = 'owner'
        self.assertEqual(self.store.total(budget), Decimal('9.26'))

    def test_units_inactive_and_empty_apu_rejected(self):
        _, apu, item = self.sample()
        wrong = self.store.save_item('', 'Longitud', 'Descripción', 'm', create_apu=False)
        with self.assertRaises(ValueError): self.store.link_apu(wrong, apu)
        with self.assertRaises(ValueError): self.store.link_apu(item, apu, '0')
        empty = self.store.save_apu('', 'Vacío', 'm²')
        self.store.link_apu(item, empty)
        budget = self.store.save_budget('', '2026-11-26', 'Obra', 'Cliente')
        with self.assertRaises(ValueError): self.store.add_line(budget, item, '1')
        with self.assertRaises(ValueError): self.store.save_apu('', 'Cambio', 'm', aid=apu)
        self.store.unlink_apu(item, empty)
        self.store.save_apu('OFF', 'Inactivo', 'm²', False, apu)
        with self.assertRaises(ValueError): self.store.add_line(budget, item, '1')

    def test_codes_concurrent_generation_and_validation(self):
        def save(index):
            store = Store(self.path)
            try:
                store.actor = 'owner'
                return store.save_resource('', f'Recurso {index}', 'Material', 'un', '1')
            finally: store.close()
        with ThreadPoolExecutor(max_workers=4) as pool:
            identifiers = list(pool.map(save, range(12)))
        self.assertEqual(len(set(identifiers)), 12)
        codes = [row['code'] for row in self.store.resources()]
        self.assertEqual(codes, [f'REC-{number:06d}' for number in range(1,13)])
        with self.assertRaises(ValueError): self.store.save_resource('rec-000001', 'Duplicado', 'Material', 'un', '1')
        for code in ['A B', '-X', 'X--Y', 'X;', 'x'*31]:
            with self.subTest(code=code), self.assertRaises(ValueError): self.store.save_resource(code, 'Inválido', 'Material', 'un', '1')

    def test_rut_check_digit_and_money(self):
        self.assertEqual(rut('12.345.678-5'), '12345678-5')
        self.assertEqual(rut('6.000.000-k'), '6000000-K')
        for value in ['12345678-9', 'ID-DEMO', '0-0', '123456785',123456785,None]:
            with self.subTest(value=value), self.assertRaises(ValueError): rut(value)
        for value in ['2026-02-30','2026-1-01',123,None]:
            with self.assertRaises(ValueError):iso_date(value)
        resource = self.store.save_resource(None, 'Nombre', 'Material', 'un', '1')
        self.assertRegex(next(row['code'] for row in self.store.resources() if row['id'] == resource), r'^REC-\d{6}$')
        with self.assertRaises(ValueError):
            self.store.save_resource(None, 'Nombre', 'Material', 'un', '1', rid=resource)
        with self.assertRaises(ValueError):self.store.save_item('',123,'Detalle','un')
        self.assertEqual(MONEY.format('1234.565'), '$ 1.234,57')
        for operation in [lambda: self.store.save_company('Empresa', '12345678-9'),
                          lambda: self.store.save_contact('Cliente', '', 'Cliente', '12345678-9')]:
            with self.assertRaises(ValueError): operation()

    def test_commitments_payment_void_and_close_do_not_double_count(self):
        bid, pid = self.project()
        self.store.set_allocations(pid, dict.fromkeys(CATEGORIES, '100'))
        commitment = self.store.add_commitment(pid, 'Material', 'Compra pendiente', '80')
        before = self.store.cost_summary(pid)[0]
        self.assertEqual((before['actual'], before['committed'], before['available']), (0,80,20))
        expense = self.store.add_expense(pid, 'Material', '2026-11-26', 'Abono', '30', commitment_id=commitment)
        after = self.store.cost_summary(pid)[0]
        self.assertEqual((after['actual'], after['committed'], after['available']), (30,50,20))
        with self.assertRaises(ValueError): self.store.add_expense(pid, 'Equipo', '2026-11-26', 'Error', '1', commitment_id=commitment)
        self.store.void_expense(pid, expense, 'Corrección')
        self.assertEqual(self.store.cost_summary(pid)[0]['committed'], 80)
        self.store.close_commitment(pid, commitment, 'Cancelado')
        self.assertEqual(self.store.cost_summary(pid)[0]['available'], 100)
        self.store.add_expense(pid, 'Material', '2026-11-26', 'Sobrecosto real', '120.01')
        self.assertEqual(self.store.cost_summary(pid)[0]['available'], Decimal('-20.01'))
        self.assertEqual(self.store.document_bytes(bid), b'%PDF-canonical')
        for state in PROJECT_STATES[2:]: self.store.advance_project(pid, state)
        with self.assertRaises(ValueError): self.store.add_commitment(pid, 'Material', 'Finalizado', '1')

    def test_new_catalog_permissions(self):
        _, apu, item = self.sample()
        self.store.actor = 'site'
        self.assertTrue(self.store.apus())
        for action in [lambda: self.store.save_apu('', 'No permitido', 'm²'),
                       lambda: self.store.link_apu(item, apu),
                       lambda: self.store.unlink_apu(item, apu)]:
            with self.assertRaises(PermissionError): action()
        self.store.actor = 'admin'
        with self.assertRaises(PermissionError): self.store.apus()

    def test_issued_totals_are_protected_in_database(self):
        bid, _ = self.project()
        line = self.store.lines(bid)[0]['id']
        for statement, args in [
            ('UPDATE issued_totals SET subtotal=? WHERE line_id=?', ('1',line)),
            ('DELETE FROM issued_totals WHERE line_id=?', (line,)),
        ]:
            with self.assertRaises(sqlite3.IntegrityError), self.store.db:
                self.store.db.execute(statement, args)

    def test_partial_payment_cannot_exceed_reservation(self):
        _, pid = self.project()
        commitment = self.store.add_commitment(pid, 'Material', 'Reserva', '10')
        with self.assertRaises(ValueError):
            self.store.add_expense(pid, 'Material', '2026-11-26', 'Exceso', '10.01', commitment_id=commitment)
        self.assertEqual(self.store.expenses(pid), [])
        self.assertEqual(self.store.commitments(pid)[0]['outstanding'], 10)


if __name__ == '__main__':
    unittest.main()
