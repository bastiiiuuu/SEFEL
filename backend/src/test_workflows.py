import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import Store, PROJECT_STATES
from documents import customer_pdf


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.s=Store(self.root/'test.sqlite3');self.s.actor='tester'
        self.s.db.execute("INSERT INTO users(name,salt,digest,iterations) VALUES('tester',x'00',x'00',1000)");self.s.db.commit()
        self.s.seed_demo();self.iid=self.s.items()[0]['id']
        self.cid=self.s.save_contact('Cliente','C-01','Cliente DEMO','12345678-5','cliente@example.test','','Dirección DEMO')
        self.bid=self.s.save_budget('B-01','2026-11-23','Estructura DEMO',client_id=self.cid)
        self.s.add_line(self.bid,self.iid,'10')

    def tearDown(self):self.s.close();self.temp.cleanup()

    def test_clients_and_suppliers_are_distinct(self):
        pid=self.s.save_contact('Proveedor','C-01','Proveedor DEMO')
        self.assertNotEqual(pid,self.cid)
        self.assertEqual(len(self.s.contacts('Proveedor')),1)
        self.assertEqual(self.s.contacts('Cliente','DEMO')[0]['id'],self.cid)
        with self.assertRaises(ValueError):self.s.save_contact('Cliente','C2','Bad',email='invalid')

    def test_supplier_relation_and_inactive_rejection(self):
        pid=self.s.save_contact('Proveedor','P-1','Proveedor DEMO')
        rid=self.s.save_resource('R-SUP','Material proveedor','Material','un','20',supplier_id=pid)
        self.assertEqual(next(r for r in self.s.resources() if r['id']==rid)['supplier_id'],pid)
        self.s.save_contact('Proveedor','P-1','Proveedor DEMO',active=False,cid=pid)
        with self.assertRaises(ValueError):self.s.save_resource('R-NEW','Material','Material','un','1',supplier_id=pid)

    def test_inactive_client_rejected(self):
        self.s.save_contact('Cliente','C-01','Cliente DEMO',active=False,cid=self.cid)
        with self.assertRaises(ValueError):self.s.issue(self.bid)
        self.assertEqual(self.s.budget(self.bid)['status'],'En elaboración')

    def test_customer_snapshot_frozen(self):
        self.s.issue(self.bid);before=self.s.customer_document(self.bid)
        self.s.save_contact('Cliente','C-01','Otro nombre',email='nuevo@example.test',cid=self.cid)
        self.assertEqual(self.s.customer_document(self.bid),before)
        self.assertNotIn('breakdown',str(before));self.assertNotIn('consumption',str(before))

    def test_failed_issue_rolls_back_all_changes(self):
        before=self.s.budget(self.bid);lines=self.s.lines(self.bid)
        with patch.object(self.s,'event',side_effect=RuntimeError('simulated storage failure')):
            with self.assertRaises(RuntimeError):self.s.issue(self.bid)
        self.assertEqual(self.s.budget(self.bid),before)
        self.assertEqual(self.s.lines(self.bid),lines)

    def test_multiple_items_and_reopen(self):
        r=self.s.save_resource('R2','Pintor','Mano de obra','h','5000')
        i=self.s.save_item('P2','Pintura','Trabajo DEMO','m²');self.s.set_component(i,r,'0.5')
        self.s.add_line(self.bid,i,'3.5')
        self.assertEqual(self.s.total(self.bid),228750)
        self.s.close();self.s=Store(self.root/'test.sqlite3');self.s.actor='tester'
        self.assertEqual(self.s.total(self.bid),228750)
        self.assertEqual(len(self.s.lines(self.bid)),2)

    def test_repeated_resource_updates_without_duplicate(self):
        rid=self.s.resources()[0]['id'];self.s.set_component(self.iid,rid,'1');self.s.set_component(self.iid,rid,'2')
        lines=[r for r in self.s.breakdown(self.iid) if r['id']==rid]
        self.assertEqual(len(lines),1);self.assertEqual(lines[0]['consumption'],'2')

    def test_budget_tax_treatment_is_explicit_and_frozen_in_lines(self):
        lines = self.s.lines(self.bid)
        parts = json.loads(lines[0]['breakdown'])
        with self.assertRaisesRegex(ValueError, 'tratamiento tributario'):
            self.s.budget_classified_sale_pricing(self.bid)
        self.s.set_budget_component_tax(self.bid, parts[0]['id'], 'full_cost')
        before = self.s.budget(self.bid)
        with self.assertRaisesRegex(ValueError, 'tratamiento tributario'):
            self.s.issue_classified(self.bid)
        self.assertEqual(self.s.budget(self.bid), before)
        for part in parts:
            treatment = 'creditable_included' if part['category'] == 'Material' else 'full_cost'
            self.s.set_budget_component_tax(self.bid, part['id'], treatment)
        result = self.s.budget_classified_sale_pricing(self.bid)
        self.assertGreater(float(result['recoverable_purchase_vat']), 0)
        self.assertEqual(len(json.loads(self.s.lines(self.bid)[0]['breakdown'])), len(parts))
        with self.assertRaisesRegex(ValueError, 'no está'):
            self.s.set_budget_component_tax(self.bid, 999999, 'full_cost')
        self.s.issue(self.bid)
        frozen = self.s.lines(self.bid)
        with self.assertRaisesRegex(ValueError, 'solo lectura'):
            self.s.set_budget_component_tax(self.bid, parts[0]['id'], 'full_cost')
        self.assertEqual(self.s.lines(self.bid), frozen)

    def test_classified_quote_snapshot_validation_and_legacy_pdf_preservation(self):
        from issued_snapshot_validation import IssuedSnapshotError, validate_sale_pricing
        for part in json.loads(self.s.lines(self.bid)[0]['breakdown']):
            self.s.set_budget_component_tax(self.bid, part['id'],
                'creditable_included' if part['category'] == 'Material' else 'full_cost')
        labor = next(part for part in json.loads(self.s.lines(self.bid)[0]['breakdown']) if part['category'] == 'Mano de obra')
        material = next(part for part in json.loads(self.s.lines(self.bid)[0]['breakdown']) if part['category'] == 'Material')
        with self.assertRaisesRegex(ValueError, 'mano de obra'):
            self.s.set_budget_component_category(self.bid, material['id'], 'Ingeniería')
        self.s.set_budget_component_category(self.bid, labor['id'], 'Ingeniería')
        self.s.set_budget_sale_pricing(self.bid, '300000.00', '12000.00')
        classified = self.s.budget_classified_sale_pricing(self.bid)
        self.assertGreater(float(classified['costs_by_category']['Ingeniería']), 0)
        self.assertEqual(classified['costs_by_category']['Mano de obra'], '0.00')
        self.assertEqual(self.s.budget_sale_pricing(self.bid), classified)
        self.s.issue_classified(self.bid)
        self.assertEqual(self.s.budget_sale_pricing(self.bid), classified)
        from decimal import Decimal
        customer = self.s.customer_document(self.bid)
        self.assertEqual(sum(Decimal(line['subtotal']) for line in customer['lines']), Decimal(classified['direct_cost']))
        self.assertEqual(customer['total'], classified['direct_cost'])
        pdf = customer_pdf(self.s, self.bid, self.root / 'classified.pdf').read_bytes()
        from io import BytesIO
        from pypdf import PdfReader
        from core import money
        text = ''.join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
        for key in ('direct_cost', 'overhead', 'profit', 'net', 'vat', 'gross_total'):
            self.assertIn(money(classified[key]), text)
        self.assertEqual(classified['gross_total'], '300000.00')
        self.assertEqual(classified['vat'], '47899.16')
        validate_sale_pricing(self.s.db)
        self.assertEqual(self.s.document_bytes(self.bid), pdf)
        with self.s.db:
            self.s.db.execute('DROP TRIGGER immutable_budget')
            wrong = {**classified, 'vat': '0.00'}
            self.s.db.execute('UPDATE budgets SET sale_pricing_snapshot=? WHERE id=?', (json.dumps(wrong), self.bid))
        with self.assertRaises(IssuedSnapshotError):
            validate_sale_pricing(self.s.db)
        self.assertEqual(self.s.document_bytes(self.bid), pdf)

    def test_pdf_immutable_bytes_and_no_internal_apu(self):
        from pypdf import PdfReader
        with self.assertRaises(ValueError):customer_pdf(self.s,self.bid,self.root/'draft.pdf')
        self.s.issue(self.bid)
        path=customer_pdf(self.s,self.bid,self.root/'customer.pdf');before=path.read_bytes()
        text=''.join(page.extract_text() for page in PdfReader(path).pages)
        self.assertIn('Cliente DEMO',text);self.assertIn('220.000',text)
        self.assertNotIn('Perfil de acero',text);self.assertNotIn('consumption',text)
        self.assertNotIn('Soldador DEMO',text)
        customer_pdf(self.s,self.bid,self.root/'reprint.pdf')
        self.assertEqual(before,(self.root/'reprint.pdf').read_bytes())
        with self.assertRaises(sqlite3.IntegrityError),self.s.db:
            self.s.db.execute('DELETE FROM customer_documents')

    def test_pdf_uses_sale_amounts_frozen_at_issue(self):
        from pypdf import PdfReader

        self.s.set_budget_sale_pricing(self.bid, '300000.01', '12000')
        self.s.add_line(self.bid, self.iid, '8')
        pricing = self.s.budget_sale_pricing(self.bid)
        self.assertEqual(pricing, {'direct_cost': '176000.00', 'overhead': '12000.00', 'profit': '64100.85',
                                   'net': '252100.85', 'vat': '47899.16', 'gross_total': '300000.01',
                                   'vat_rate': '0.19', 'gross_override': '300000.01'})
        self.s.issue(self.bid)
        self.assertEqual(self.s.budget_sale_pricing(self.bid), pricing)
        with self.assertRaises(ValueError):
            self.s.set_budget_sale_pricing(self.bid, None, '0')
        path = customer_pdf(self.s, self.bid, self.root / 'commercial.pdf')
        text = ''.join(page.extract_text() for page in PdfReader(path).pages)
        for value in ('SEFEL LTDA.', 'sefel.ltda@gmail.com', '176.000,00', '12.000,00',
                      '64.100,85', '252.100,85', '47.899,16', '300.000,01', 'Firma del Cliente'):
            self.assertIn(value, text)
        for value in ('COTIZACIÓN', 'Datos Empresa', 'Datos Cliente', 'COSTO DIRECTO',
                      'GG', 'UTILIDAD', 'NETO', 'IVA 19 %', 'Consideraciones', 'Firma de la Empresa'):
            self.assertIn(value, text)

    def test_no_project_until_delivery_is_recorded(self):
        with self.assertRaises(ValueError):self.s.mark_sent(self.bid)
        self.s.issue(self.bid)
        with self.assertRaises(ValueError):self.s.mark_sent(self.bid)
        customer_pdf(self.s,self.bid,self.root/'p.pdf');self.s.mark_sent(self.bid)
        self.assertEqual(self.s.projects()[0]['state'],PROJECT_STATES[0])

    def test_four_project_states_keep_budget_frozen(self):
        self.s.issue(self.bid);customer_pdf(self.s,self.bid,self.root/'p.pdf');self.s.mark_sent(self.bid)
        before=self.s.customer_document(self.bid);pid=self.s.projects()[0]['id']
        with self.assertRaises(PermissionError):self.s.advance_project(pid,PROJECT_STATES[1])
        self.s.db.execute('INSERT INTO installation_owner(id,account) VALUES(1,?)', ('tester',))
        self.s.db.commit()
        with self.assertRaises(ValueError):self.s.advance_project(pid,PROJECT_STATES[2])
        for state in PROJECT_STATES[1:]:self.s.advance_project(pid,state)
        with self.assertRaises(ValueError):self.s.advance_project(pid,PROJECT_STATES[2])
        self.s.advance_project(pid,PROJECT_STATES[2], 'Cierre por error')
        self.assertEqual(self.s.projects()[0]['state'],PROJECT_STATES[2])
        self.s.advance_project(pid,PROJECT_STATES[3])
        with self.assertRaises(ValueError):self.s.advance_project(pid,PROJECT_STATES[0], 'Salto inválido')
        self.assertEqual(self.s.projects()[0]['state'],PROJECT_STATES[3])
        self.assertEqual(self.s.customer_document(self.bid),before)

    def test_legacy_migration_preserves_issued_prices(self):
        path=self.root/'legacy.sqlite3';con=sqlite3.connect(path)
        con.executescript('''
        CREATE TABLE resources(id INTEGER PRIMARY KEY,code TEXT UNIQUE,name TEXT,category TEXT,unit TEXT,price TEXT,active INTEGER);
        CREATE TABLE items(id INTEGER PRIMARY KEY,code TEXT UNIQUE,name TEXT,description TEXT,unit TEXT,active INTEGER);
        CREATE TABLE apus(id INTEGER PRIMARY KEY,item_id INTEGER UNIQUE REFERENCES items(id));
        CREATE TABLE components(apu_id INTEGER REFERENCES apus(id),resource_id INTEGER REFERENCES resources(id),consumption TEXT,PRIMARY KEY(apu_id,resource_id));
        CREATE TABLE budgets(id INTEGER PRIMARY KEY,code TEXT UNIQUE,date TEXT,project TEXT,client TEXT,status TEXT,issued_at TEXT);
        CREATE TABLE budget_lines(id INTEGER PRIMARY KEY,budget_id INTEGER REFERENCES budgets(id),item_id INTEGER REFERENCES items(id),code TEXT,name TEXT,unit TEXT,quantity TEXT,unit_price TEXT,breakdown TEXT,UNIQUE(budget_id,item_id));
        INSERT INTO resources VALUES(1,'R','Recurso','Material','un','10',1);
        INSERT INTO items VALUES(1,'P','Partida','Descripción','un',1);
        INSERT INTO apus VALUES(1,1);
        INSERT INTO components VALUES(1,1,'2');
        INSERT INTO budgets VALUES(1,'OLD','2026-11-23','Obra','Cliente previo','Emitido','2026-11-23');
        INSERT INTO budget_lines VALUES(1,1,1,'P','Partida','un','3','20','[]');
        PRAGMA user_version=1;
        ''');con.close()
        migrated=Store(path);migrated.actor='tester'
        migrated.db.execute("INSERT INTO users(name,salt,digest,iterations) VALUES('tester',x'00',x'00',1000)");migrated.db.commit()
        try:
            self.assertEqual(migrated.total(1),60)
            self.assertEqual(migrated.budget(1)['status'],'Emitido')
            self.assertEqual(migrated.customer_document(1)['client'],'Cliente previo')
            self.assertEqual(migrated.db.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(migrated.db.execute('PRAGMA user_version').fetchone()[0],6)
        finally:migrated.close()
        backups=list(self.root.glob('legacy-antes-*.sqlite3'));self.assertEqual(len(backups),1)
        backup=sqlite3.connect(backups[0])
        try:self.assertEqual(backup.execute('PRAGMA user_version').fetchone()[0],1)
        finally:backup.close()


if __name__=='__main__':unittest.main(verbosity=2)
