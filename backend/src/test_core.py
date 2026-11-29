import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
from core import Store, amount


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'test.sqlite3'
        self.s=Store(self.path)
        self.s.actor='tester'
        self.s.db.execute("INSERT INTO users(name,salt,digest,iterations,role) VALUES('tester',x'00',x'00',1000,'Cargo Mayor')");self.s.db.commit()

    def tearDown(self):
        self.s.close();self.tmp.cleanup()

    def sample(self):
        self.s.seed_demo()
        return self.s.items()[0]['id']

    def budget(self):
        return self.s.save_budget('TEST-1','2026-11-23','Proyecto de prueba','Cliente DEMO')

    def test_independent_calculation(self):
        iid=self.sample()
        self.assertEqual(self.s.apu_cost(iid),Decimal('22000'))
        bid=self.budget();self.s.add_line(bid,iid,'10')
        self.assertEqual(self.s.total(bid),Decimal('220000'))

    def test_precision_and_half_up(self):
        r=self.s.save_resource('R','Nombre','Material','un','1')
        i=self.s.save_item('P','Trabajo','Descripción','un')
        self.s.set_component(i,r,'0.5')
        self.assertEqual(self.s.apu_cost(i),Decimal('0.50'))
        self.assertEqual(amount('1,2345'),Decimal('1.2345'))

    def test_invalid_numbers_and_required(self):
        for value in ['-1','NaN','Infinity','1e3','1.12345','1000000001','1.000.000']:
            with self.subTest(value=value),self.assertRaises(ValueError):amount(value)
        for value in ['0','-1']:
            with self.assertRaises(ValueError):amount(value,positive=True)
        with self.assertRaises(ValueError):self.s.save_resource('','', 'Material','un','0')
        self.assertEqual(amount('0'),0)

    def test_inactive_resource_cannot_be_added(self):
        iid=self.sample();r=self.s.resources()[0]
        self.s.save_resource(r['code'],r['name'],r['category'],r['unit'],r['price'],False,r['id'])
        with self.assertRaises(ValueError):self.s.set_component(iid,r['id'],'1')
        with self.assertRaises(ValueError):self.s.add_line(self.budget(),iid,'10')

    def test_inactive_item_cannot_be_added(self):
        iid=self.sample();r=self.s.items()[0]
        self.s.save_item(r['code'],r['name'],r['description'],r['unit'],False,iid)
        with self.assertRaises(ValueError):self.s.add_line(self.budget(),iid,'1')

    def test_issued_snapshot_survives_master_changes(self):
        iid=self.sample();bid=self.budget();self.s.add_line(bid,iid,'10');self.s.issue(bid)
        before=self.s.lines(bid)
        r=self.s.resources()[0]
        self.s.save_resource(r['code'],r['name'],r['category'],r['unit'],'2200',True,r['id'])
        self.assertEqual(self.s.lines(bid),before)
        self.assertEqual(self.s.total(bid),220000)
        self.assertNotEqual(self.s.apu_cost(iid),22000)

    def test_issued_edit_and_sql_write_blocked(self):
        iid=self.sample();bid=self.budget();self.s.add_line(bid,iid,'10');self.s.issue(bid)
        with self.assertRaises(ValueError):self.s.add_line(bid,iid,'20')
        with self.assertRaises(sqlite3.IntegrityError),self.s.db:
            self.s.db.execute('DELETE FROM budget_lines WHERE budget_id=?',(bid,))
        with self.assertRaises(sqlite3.IntegrityError),self.s.db:
            self.s.db.execute("UPDATE budgets SET status='En elaboración' WHERE id=?",(bid,))

    def test_issue_empty_rollback(self):
        bid=self.budget()
        with self.assertRaises(ValueError):self.s.issue(bid)
        self.assertEqual(self.s.budget(bid)['status'],'En elaboración')

    def test_draft_edit_remove_and_persistence(self):
        iid=self.sample();bid=self.budget();self.s.add_line(bid,iid,'10');self.s.add_line(bid,iid,'2')
        self.assertEqual(self.s.total(bid),44000)
        self.s.save_budget('TEST-1','2026-11-24','Modificado','Cliente',bid)
        self.s.close();self.s=Store(self.path);self.s.actor='tester'
        self.assertEqual(self.s.total(bid),44000)
        self.s.remove_line(bid,self.s.lines(bid)[0]['id']);self.assertEqual(self.s.total(bid),0)

    def test_sql_injection_treated_as_data(self):
        text="x'); DROP TABLE resources; --"
        self.s.save_resource('R',text,'Material','un','10')
        self.assertEqual(self.s.resources()[0]['name'],text)
        self.assertEqual(len(self.s.resources("' OR 1=1 --")),0)

    def test_unique_and_foreign_keys(self):
        self.sample();r=self.s.resources()[0]
        with self.assertRaises(ValueError):self.s.save_resource(r['code'],'Duplicate','Material','un','10')
        with self.assertRaises(sqlite3.IntegrityError),self.s.db:
            self.s.db.execute('INSERT INTO components VALUES(9999,9999,?)',('1',))

    def test_backup_reopens(self):
        iid=self.sample();bid=self.budget();self.s.add_line(bid,iid,'10')
        path=Path(self.tmp.name)/'backup.sqlite3';self.s.backup(path)
        restored=Store(path);restored.actor='tester'
        try:self.assertEqual(restored.total(bid),220000)
        finally:restored.close()

    def test_login_lockout_survives_restart_and_expires(self):
        self.s.db.execute('DELETE FROM users');self.s.db.commit()
        with patch('core.ITERATIONS',1000):self.s.create_admin('admin','contraseña-prueba-2026')
        for _ in range(3):
            with self.assertRaises(ValueError):self.s.login('admin','incorrecta')
        self.s.close();self.s=Store(self.path)
        with self.assertRaises(ValueError):self.s.login('admin','contraseña-prueba-2026')
        with patch('core.time.time',return_value=9999999999):self.s.login('admin','contraseña-prueba-2026')
        self.assertEqual(self.s.actor,'admin')
        audit=[dict(r) for r in self.s.db.execute("SELECT * FROM audit WHERE event='inicio de sesión'")]
        self.assertEqual(len(audit),5)
        self.assertNotIn('incorrecta',json.dumps(audit))
        self.assertTrue(all(a['at'] and a['device'] and a['app'] for a in audit))

    def test_access_requires_session(self):
        self.s.actor=None
        with self.assertRaises(PermissionError):self.s.resources()
        with self.assertRaises(PermissionError):self.s.save_resource('R','N','Material','un','1')

    def test_initial_account_no_default_and_not_overwritten(self):
        self.s.db.execute('DELETE FROM users');self.s.db.commit()
        self.assertFalse(self.s.has_users())
        with self.assertRaises(ValueError):self.s.create_admin('admin','short')
        with patch('core.ITERATIONS',1000):self.s.create_admin('admin','contraseña-prueba-2026')
        with patch('core.ITERATIONS',1000),self.assertRaises(ValueError):self.s.create_admin('other','contraseña-prueba-2026')
        self.assertNotIn('contraseña-prueba-2026',self.path.read_bytes().decode('latin1'))

    def test_actual_invalid_calendar_date(self):
        with self.assertRaises(ValueError):self.s.save_budget('B','2026-02-30','Proyecto')


if __name__=='__main__':unittest.main(verbosity=2)
