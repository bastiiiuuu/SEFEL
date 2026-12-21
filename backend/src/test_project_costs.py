import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from core import Store, CATEGORIES, PROJECT_STATES


class ProjectCostTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'costs.sqlite3'
        self.s=Store(self.path)
        with self.s.db:
            for name,role in [('owner','Cargo Mayor'),('admin','Administrador'),('site','Jefe de Terreno')]:
                self.s.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,1000,?)',(name,b'0',b'0',role))
        with self.s.db:self.s.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'owner')")
        self.s.actor='owner';self.s.seed_demo()
        self.bid=self.s.save_budget('COST-01','2026-11-23','Proyecto','Cliente')
        self.s.add_line(self.bid,self.s.items()[0]['id'],'2');self.s.issue(self.bid)
        self.s.document_bytes(self.bid,b'%PDF-TEST-canonical');self.s.mark_sent(self.bid)
        self.pid=self.s.projects()[0]['id'];self.s.advance_project(self.pid,PROJECT_STATES[1])

    def tearDown(self):self.s.close();self.tmp.cleanup()

    def test_snapshot_and_real_cost_balance(self):
        summary={r['category']:r for r in self.s.cost_summary(self.pid)}
        self.assertEqual(summary['Material']['planned'],20000)
        self.assertEqual(summary['Mano de obra']['planned'],16000)
        self.assertEqual(summary['Equipo']['planned'],8000)
        self.s.add_expense(self.pid,'Material','2026-11-23','Compra acero','23000')
        self.s.add_expense(self.pid,'Mano de obra','2026-11-23','Anticipo','3000')
        self.s.add_expense(self.pid,'Mano de obra','2026-11-23','Pago saldo','9000')
        summary={r['category']:r for r in self.s.cost_summary(self.pid)}
        self.assertEqual(summary['Material']['balance'],-3000)
        self.assertEqual(summary['Mano de obra']['actual'],12000)
        self.assertEqual(sum(r['balance'] for r in summary.values()),9000)
        with self.s.db:self.s.db.execute("UPDATE resources SET price='1'")
        self.assertEqual(self.s.cost_summary(self.pid)[0]['planned'],20000)
        self.assertEqual(self.s.total(self.bid),44000)
        self.assertEqual(self.s.document_bytes(self.bid),b'%PDF-TEST-canonical')

    def test_allocations_persist_without_changing_customer_document(self):
        values=dict.fromkeys(CATEGORIES,'10000');values['Material']='50000'
        self.s.set_allocations(self.pid,values)
        self.s.close();self.s=Store(self.path);self.s.actor='owner'
        self.assertEqual(self.s.cost_summary(self.pid)[0]['planned'],50000)
        self.assertEqual(self.s.customer_document(self.bid)['total'], self.s.budget_sale_pricing(self.bid)['direct_cost'])
        self.assertEqual(self.s.document_bytes(self.bid),b'%PDF-TEST-canonical')

    def test_void_keeps_history_and_recalculates(self):
        eid=self.s.add_expense(self.pid,'Material','2026-11-23','Error','23000')
        self.s.void_expense(self.pid,eid,'Registro duplicado')
        self.assertEqual(self.s.cost_summary(self.pid)[0]['balance'],20000)
        self.assertEqual(self.s.expenses(self.pid)[0]['void_reason'],'Registro duplicado')
        with self.assertRaises(ValueError):self.s.void_expense(self.pid,eid,'Otra vez')

    def test_validation_and_permissions(self):
        for value in ['-1','0','NaN','1000000001']:
            with self.assertRaises(ValueError):self.s.add_expense(self.pid,'Material','2026-11-23','Compra',value)
        with self.assertRaises(ValueError):self.s.add_expense(self.pid,'Otro','2026-11-23','Compra','1')
        with self.assertRaises(ValueError):self.s.add_expense(self.pid,'Material','2026-99-99','Compra','1')
        with self.assertRaises(ValueError):self.s.set_allocations(self.pid,{'Material':'1'})
        self.s.actor='site'
        with self.assertRaises(PermissionError):
            self.s.add_expense(self.pid,'Equipo','2026-11-23','Arriendo','500')
        with self.s.db:
            self.s.db.execute('INSERT INTO project_assignments VALUES(?,?)', (self.pid, 'site'))
        self.s.add_expense(self.pid,'Equipo','2026-11-23','Arriendo','500')
        with self.assertRaises(PermissionError):self.s.set_allocations(self.pid,dict.fromkeys(CATEGORIES,'1'))
        self.s.actor='admin'
        for action in [lambda:self.s.cost_summary(self.pid),lambda:self.s.add_expense(self.pid,'Equipo','2026-11-23','Arriendo','1')]:
            with self.assertRaises(PermissionError):action()

    def test_finalized_is_read_only(self):
        for state in PROJECT_STATES[2:]:self.s.advance_project(self.pid,state)
        self.assertTrue(self.s.cost_summary(self.pid))
        with self.assertRaises(ValueError):self.s.add_expense(self.pid,'Equipo','2026-11-23','Arriendo','1')
        with self.assertRaises(ValueError):self.s.set_allocations(self.pid,dict.fromkeys(CATEGORIES,'1'))

    def test_v4_migration_backs_up_and_preserves_pdf(self):
        self.s.close()
        db=sqlite3.connect(self.path)
        db.executescript('DROP TABLE expense_commitments; DROP TABLE project_commitments; DROP TABLE issued_totals; DROP TABLE item_apus; DROP TABLE apu_components; DROP TABLE apu_catalog; DROP TABLE project_expenses; DROP TABLE project_allocations; PRAGMA user_version=4;');db.close()
        self.s=Store(self.path);self.s.actor='owner'
        self.assertEqual(self.s.document_bytes(self.bid),b'%PDF-TEST-canonical')
        self.assertEqual(self.s.db.execute('PRAGMA foreign_key_check').fetchall(),[])
        backups=list(self.path.parent.glob('*-antes-v6-*.sqlite3'));self.assertEqual(len(backups),1)
        db=sqlite3.connect(backups[0])
        try:self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],4)
        finally:db.close()


if __name__=='__main__':unittest.main()
