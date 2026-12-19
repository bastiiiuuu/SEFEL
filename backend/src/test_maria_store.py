"""Real-engine tests, enabled explicitly against an isolated local MariaDB.

Set SEFEL_MARIA_TEST_CONFIG to a JSON file naming a disposable sefel_test_* DB.
Each cleanup is scoped to the local schema created by that test.
"""
import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import Store
from maria_store import MariaStore,Connection,mysql_sql
from migrate_to_maria import migrate,validate_source_schema
from server_backup import backup as scheduled_backup
from api_server import create_app
from fastapi.testclient import TestClient
from test_database_cleanup import provision_test_database


class SQLTranslationTests(unittest.TestCase):
    def test_unexpected_source_schema_is_rejected_before_target_ddl(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Store(Path(directory)/'source.sqlite3')
            try:
                validate_source_schema(source.db)
                with source.db:source.db.execute('ALTER TABLE resources ADD COLUMN unexpected TEXT')
                with self.assertRaises(ValueError):validate_source_schema(source.db)
                with source.db:source.db.execute('CREATE TABLE "unexpected`identifier"(id INTEGER)')
                with self.assertRaises(ValueError):validate_source_schema(source.db)
            finally:source.close()

    def test_bound_upsert_and_transaction_translation(self):
        self.assertEqual(mysql_sql('BEGIN IMMEDIATE'),None)
        self.assertEqual(mysql_sql("SELECT '?' AS literal WHERE id=?"),"SELECT '?' AS literal WHERE id=%s")
        self.assertEqual(mysql_sql('INSERT INTO components VALUES(?,?,?) ON CONFLICT(apu_id,resource_id) DO UPDATE SET consumption=excluded.consumption'),
                         'INSERT INTO components VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE consumption=VALUES(consumption)')


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'),'Real-engine config not provided')
class MariaIntegrationTests(unittest.TestCase):
    def test_synthetic_v5_upgrade_and_guarded_rollback(self):
        import pymysql
        from academic_features import TABLES
        from maria_store import schema_from_sqlite
        from test_database_cleanup import drop_created_database
        from upgrade_maria import main as upgrade_cli, rollback, upgrade

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_v5_' + token
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                               password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
            self.addCleanup(drop_created_database, config.copy(), 'v5', token)
        finally:
            admin.close()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = Store(root / 'schema.sqlite3')
            connection = Connection(config)
            try:
                for statement in schema_from_sqlite(reference.db):
                    table = statement.split('`')[1]
                    if table not in TABLES:
                        connection.execute(statement)
                connection.execute('CREATE TABLE sefel_metadata(schema_version INT PRIMARY KEY)')
                connection.execute('INSERT INTO sefel_metadata VALUES(5)')
                connection.execute('INSERT INTO items VALUES(?,?,?,?,?,?)',
                                   (1, 'PAR-HIST', 'Partida histórica', 'Reconstrucción de ensayo', 'kg', 1))
                connection.execute('INSERT INTO apus VALUES(?,?)', (1, 1))
            finally:
                connection.close()
                reference.close()

            backups = root / 'backups'
            private_config = root / 'private.json'
            private_config.write_text(json.dumps(config), encoding='utf-8')
            original_config = private_config.read_bytes()
            with patch('sys.argv', ['upgrade', '--config', str(private_config), '--backups',
                                    str(backups), '--report', str(private_config)]):
                with self.assertRaisesRegex(ValueError, 'ruta del informe está ocupada'):
                    upgrade_cli()
            self.assertEqual(private_config.read_bytes(), original_config)
            self.assertEqual(list(backups.glob('*.sqlite3')), [])
            connection = Connection(config)
            try:
                self.assertEqual(connection.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version'], 5)
            finally:
                connection.close()

            report = root / 'upgrade.json'
            self.assertEqual(upgrade(config, backups, report)['status'], 'UPGRADED_VERIFIED')
            self.assertEqual(rollback(config, report)['status'], 'ROLLED_BACK_WITHOUT_BUSINESS_CHANGES')
            previous_report = report.read_bytes()
            with patch('upgrade_maria.json.dump', side_effect=OSError('Escritura de ensayo')):
                with self.assertRaisesRegex(OSError, 'Escritura de ensayo'):
                    upgrade(config, backups, report)
            self.assertEqual(report.read_bytes(), previous_report)
            self.assertEqual(list(root.glob('.upgrade.json-*')), [])
            self.assertEqual(upgrade(config, backups, report)['status'], 'UPGRADED_VERIFIED')
            connection = Connection(config)
            try:
                self.assertEqual(connection.execute('SELECT code FROM items').fetchone()['code'], 'PAR-HIST')
                original_name = connection.execute('SELECT name FROM apu_catalog WHERE id=1').fetchone()['name']
                connection.execute('UPDATE apu_catalog SET name=? WHERE id=1', ('Cambio posterior',))
                with self.assertRaisesRegex(ValueError, 'cambios posteriores'):
                    rollback(config, report)
                self.assertEqual(connection.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version'], 6)

                connection.execute('UPDATE apu_catalog SET name=? WHERE id=1', (original_name,))
                connection.execute('CREATE TABLE project_periods (id INT PRIMARY KEY, amount INT NOT NULL)')
                connection.execute('INSERT INTO project_periods VALUES(1,25)')
                with self.assertRaisesRegex(ValueError, 'inventario'):
                    rollback(config, report)
                self.assertEqual(connection.execute('SELECT schema_version FROM sefel_metadata').fetchone()['schema_version'], 6)
                self.assertEqual(connection.execute('SELECT amount FROM project_periods WHERE id=1').fetchone()['amount'], 25)
            finally:
                connection.close()

    def test_migration_workflow_backup_and_immutability(self):
        config=json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertTrue(config['database'].startswith('sefel_test_'))
        self.assertEqual(config.get('host','127.0.0.1'),'127.0.0.1')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'source.sqlite3';s=Store(path)
            try:
                with patch('core.ITERATIONS',1000):s.create_admin('owner','test-password-2026')
                s.login('owner','test-password-2026')
                with s.db:s.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'owner')")
                s.seed_demo()
                bid=s.save_budget('M-1','2026-11-24','Trabajo','Cliente');s.add_line(bid,s.items()[0]['id'],'2');s.issue(bid)
                s.document_bytes(bid,b'%PDF-test-canonical');s.mark_sent(bid)
            finally:s.close()
            report=migrate(path,config,Path(directory)/'manifest.json')
            self.assertTrue(all(r['matched'] for r in report['tables'].values()))
            target=MariaStore(config,Path(directory)/'cache')
            try:
                target.login('owner','test-password-2026')
                self.assertEqual(target.total(bid),44000)
                self.assertEqual(target.document_bytes(bid),b'%PDF-test-canonical')
                self.assertTrue(target.allowed('catalog'))
                rid=target.save_resource('NEW','Material','Material','un','15');iid=target.save_item('NEW','Partida','Descripción','un')
                target.set_component(iid,rid,'2');target.set_component(iid,rid,'3')
                self.assertEqual(target.apu_cost(iid),45)
                target.save_company('SEFEL');target.save_company('SEFEL actualizado')
                pid=target.projects()[0]['id'];target.advance_project(pid,'Proyecto Aprobado')
                target.add_expense(pid,'Material','2026-11-24','Compra','23000')
                self.assertEqual(target.cost_summary(pid)[0]['balance'],-3000)
                with self.assertRaises(ValueError):
                    with target.db:target.db.execute('UPDATE budgets SET code=? WHERE id=?',('CHANGED',bid))
                backup=Path(directory)/'backup.sqlite3';target.backup(backup)
                recovered=Store(backup);recovered.actor='owner'
                try:
                    self.assertEqual(recovered.document_bytes(bid),b'%PDF-test-canonical')
                    self.assertEqual(recovered.total(bid),44000)
                    self.assertEqual(recovered.cost_summary(pid)[0]['balance'],-3000)
                finally:recovered.close()
            finally:target.close()
            with self.assertRaises(ValueError):migrate(path,config,Path(directory)/'repeat.json')
            app=create_app(path,Path(directory)/'sessions.sqlite3',store_factory=lambda:MariaStore(config,Path(directory)/'cache'),trusted_hosts=('testserver',))
            with TestClient(app,client=('192.0.2.20',50000)) as client:
                headers={'Authorization':'Bearer '+client.post('/v1/login',json={'name':'owner','password':'test-password-2026'}).json()['token']}
                response=client.post('/v1/call',headers=headers,json={'method':'resources'})
                self.assertEqual(response.status_code,200,response.text)
                headers['If-Match']=response.headers['X-SEFEL-Revision']
                response=client.post('/v1/call',headers=headers,json={'method':'save_resource','args':['API-M','Material API','Material','un','25']})
                self.assertEqual(response.status_code,200,response.text)
            runtime_path=Path(directory)/'runtime.json'
            provision_test_database(self, path, config, secrets.token_hex(8), runtime_path,
                                    Path(directory) / 'provision.json')
            runtime=json.loads(runtime_path.read_text())
            limited=MariaStore(runtime,Path(directory)/'cache')
            try:
                import pymysql
                with self.assertRaises(pymysql.MySQLError):limited.db.execute('SELECT * FROM `'+config['database']+'`.users')
                with self.assertRaises(pymysql.MySQLError):limited.db.execute('CREATE TABLE no_runtime_ddl(id INT)')
            finally:limited.close()
            result=scheduled_backup(runtime,Path(directory)/'scheduled')
            self.assertTrue(result.with_suffix('.sha256').exists())


if __name__=='__main__':unittest.main()
