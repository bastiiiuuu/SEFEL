import tempfile
import unittest
from pathlib import Path
from core import Store
from unittest.mock import patch

class RoleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'roles.sqlite3')
        with self.s.db:
            for name,role in [('admin','Administrador'),('gerencia','Cargo Mayor'),('terreno','Jefe de Terreno')]:
                self.s.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,1000,?)',(name,b'0',b'0',role))
        self.s.actor='gerencia';self.s.seed_demo()
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def test_admin_security_only(self):
        self.s.actor='admin';self.assertEqual(len(self.s.accounts()),3);self.s.security_events()
        for action in [self.s.resources,self.s.items,self.s.budgets,self.s.projects,lambda:self.s.contacts('Cliente'),lambda:self.s.backup(Path(self.tmp.name)/'copy.sqlite3'),lambda:self.s.rows('SELECT * FROM budget_lines')]:
            with self.assertRaises(PermissionError):action()
    def test_terrain_cannot_edit_master_or_apu(self):
        self.s.actor='terreno';iid=self.s.items()[0]['id'];rid=self.s.resources()[0]['id']
        self.assertTrue(self.s.breakdown(iid))
        for action in [lambda:self.s.set_component(iid,rid,'1'),lambda:self.s.remove_component(iid,rid),lambda:self.s.save_resource('X','X','Material','un','1'),lambda:self.s.save_contact('Cliente','X','Cliente'),self.s.security_events,self.s.accounts]:
            with self.assertRaises(PermissionError):action()
    def test_terrain_can_prepare_budget(self):
        self.s.actor='terreno';bid=self.s.save_budget('T-01','2026-11-23','Trabajo','Cliente DEMO');self.s.add_line(bid,self.s.items()[0]['id'],'2')
        self.assertEqual(self.s.total(bid),44000);self.s.issue(bid)
    def test_owner_no_security_logs(self):
        self.s.actor='gerencia';self.s.save_resource('X','Nombre','Material','un','10')
        with self.assertRaises(PermissionError):self.s.security_events()
    def test_unknown_identity_denied(self):
        self.s.actor='not-a-user'
        with self.assertRaises(PermissionError):self.s.resources()
    def test_admin_creates_account_with_hash_and_role(self):
        self.s.actor='admin'
        with patch('core.ITERATIONS',1000):self.s.create_account('nuevo.terreno','password-de-prueba-2026','Jefe de Terreno')
        self.s.login('nuevo.terreno','password-de-prueba-2026');self.assertEqual(self.s.role(),'Jefe de Terreno')
        with self.assertRaises(PermissionError):self.s.create_account('otra','password-de-prueba-2026','Administrador')
    def test_block_revokes_existing_business_session_and_unblock(self):
        self.s.actor='admin'
        with patch('core.time.time',return_value=10000000000):self.s.block_account('terreno')
        self.s.actor='terreno'
        with patch('core.time.time',return_value=10000000001),self.assertRaises(PermissionError):self.s.resources()
        self.s.actor='admin';self.s.unblock_account('terreno')
        self.s.actor='terreno';self.assertTrue(self.s.resources())
    def test_three_failures_lock_exactly_eight_hours(self):
        self.s.actor='admin'
        with patch('core.ITERATIONS',1000):self.s.create_account('prueba8','password-de-prueba-2026','Jefe de Terreno')
        with patch('core.time.time',return_value=10000000000):
            for _ in range(3):
                with self.assertRaises(ValueError):self.s.login('prueba8','incorrecta')
        row=self.s.db.execute("SELECT locked_until FROM users WHERE name='prueba8'").fetchone()
        self.assertEqual(row['locked_until'],10000028800)
        with patch('core.time.time',return_value=10000028799),self.assertRaises(ValueError):self.s.login('prueba8','password-de-prueba-2026')
        with patch('core.time.time',return_value=10000028801):self.s.login('prueba8','password-de-prueba-2026')
    def test_self_lock_and_unauthorized_account_changes_rejected(self):
        self.s.actor='admin'
        with self.assertRaises(ValueError):self.s.block_account('admin')
        self.s.actor='gerencia'
        with self.assertRaises(PermissionError):self.s.block_account('terreno')
        with self.assertRaises(PermissionError):self.s.unblock_account('terreno')
    def test_invalid_new_account_rejected(self):
        self.s.actor='admin'
        with self.assertRaises(ValueError):self.s.create_account('../bad','password-de-prueba-2026','Administrador')
        with self.assertRaises(ValueError):self.s.create_account('valid','short','Jefe de Terreno')
        with self.assertRaises(ValueError):self.s.create_account('valid','password-de-prueba-2026','superuser')

if __name__=='__main__':unittest.main()
