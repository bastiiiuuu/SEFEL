import json
import os
import secrets
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import pymysql

from core import Store
from maria_store import Connection, protection_triggers
from migrate_to_maria import migrate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from check_native_restore import check_restore


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class NativeRestoreCheckTests(unittest.TestCase):
    def test_requires_complete_triggers_and_locked_definer_with_direct_grants(self):
        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_definer_' + token
        user = 'sefel_fixture_' + secrets.token_hex(8)
        host = 'localhost'
        account = f"'{user}'@'{host}'"
        with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}`")

        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'definer', token)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO budgets(code,date,project,client,status) VALUES(?,?,?,?,?)",
                                 ('PRE-TRIGGER', '2026-12-17', 'Proyecto sintético', '', 'En elaboración'))
            migrate(source, config, Path(directory) / 'import.json')

        with closing(Connection(config)) as db:
            db.execute(f'CREATE USER {account}')
            try:
                definitions = protection_triggers()
                before = check_restore(config, user, host)
                self.assertEqual(len(before['unexpected_definer_triggers']), len(definitions))
                self.assertFalse(before['definer_locked'])
                db.execute(f'ALTER USER {account} ACCOUNT LOCK')
                for definition in definitions:
                    name = definition.split()[2]
                    db.execute(f'DROP TRIGGER `{name}`')
                    db.execute(definition.replace('CREATE TRIGGER', f'CREATE DEFINER={account} TRIGGER', 1))

                denied = check_restore(config, user, host)
                self.assertEqual(denied['observed_expected_triggers'], len(definitions))
                self.assertTrue(denied['definer_locked'])
                self.assertFalse(denied['passed'])
                tables = {definition.split()[6] for definition in definitions}
                self.assertEqual(len(denied['missing_direct_grants']), 2 * len(tables))
                with self.assertRaises(pymysql.err.OperationalError) as missing_trigger:
                    db.execute("UPDATE budgets SET project='Cambio' WHERE code='PRE-TRIGGER'")
                self.assertEqual(missing_trigger.exception.args[0], 1142)
                for table in sorted(tables):
                    db.execute(f"GRANT SELECT, TRIGGER ON `{config['database']}`.`{table}` TO {account}")
                self.assertTrue(check_restore(config, user, host)['passed'])
                db.execute("UPDATE budgets SET project='Cambio' WHERE code='PRE-TRIGGER'")
                self.assertEqual(db.execute("SELECT project FROM budgets WHERE code='PRE-TRIGGER'").fetchone()['project'],
                                 'Cambio')
                db.execute("UPDATE budgets SET status='Emitido' WHERE code='PRE-TRIGGER'")
                with self.assertRaisesRegex(ValueError, 'Documento emitido protegido'):
                    db.execute("UPDATE budgets SET project='Alteración' WHERE code='PRE-TRIGGER'")
                self.assertEqual(db.execute("SELECT project FROM budgets WHERE code='PRE-TRIGGER'").fetchone()['project'],
                                 'Cambio')

                missing = check_restore(config, user, host, require_empty_worker_resets=True)
                self.assertEqual(missing['worker_password_resets'], 'missing')
                self.assertFalse(missing['passed'])
                reset_migration = Path(__file__).resolve().parents[2] / 'database' / '013_worker_password_resets.sql'
                db.execute(reset_migration.read_text(encoding='utf-8'))
                empty = check_restore(config, user, host, require_empty_worker_resets=True)
                self.assertEqual(empty['worker_password_resets'], 'empty')
                self.assertTrue(empty['passed'])

                with db:
                    worker = db.execute(
                        'INSERT INTO worker_enrollment(rut,state,expires,authorized_by,created_at) VALUES(?,?,?,?,?)',
                        ('12345678-5', 'authorized', 0, 'fixture', '2026-12-01'),
                    ).lastrowid
                    db.execute('INSERT INTO worker_password_resets VALUES(?,?,?,?)',
                               (worker, secrets.token_bytes(32), 2, 1))
                populated = check_restore(config, user, host, require_empty_worker_resets=True)
                self.assertEqual(populated['worker_password_resets'], 'populated')
                self.assertFalse(populated['passed'])
                self.assertTrue(check_restore(config, user, host)['passed'])
                self.assertEqual(db.execute('SELECT COUNT(*) AS n FROM worker_password_resets').fetchone()['n'], 1)

                progress_migration = Path(__file__).resolve().parents[2] / 'database' / '015_project_progress.sql'
                progress_triggers = [sql.strip() for sql in progress_migration.read_text(encoding='utf-8').split(';')
                                     if sql.strip().startswith('CREATE TRIGGER IF NOT EXISTS keep_project_progress_')]
                self.assertEqual(len(progress_triggers), 2)
                for sql in progress_triggers:
                    db.execute('DROP TRIGGER ' + sql.split()[5])
                    db.execute(sql.replace('CREATE TRIGGER', f'CREATE DEFINER={account} TRIGGER', 1))
                self.assertTrue(check_restore(config, user, host)['passed'])

                migration = Path(__file__).resolve().parents[2] / 'database' / '006_budget_revisions.sql'
                revisions = [sql.strip() for sql in migration.read_text(encoding='utf-8').split(';')
                             if sql.strip().startswith('CREATE TRIGGER IF NOT EXISTS protect_revision_')]
                self.assertEqual(len(revisions), 2)
                for sql in revisions:
                    db.execute('DROP TRIGGER ' + sql.split()[5])
                    db.execute(sql.replace('CREATE TRIGGER', f'CREATE DEFINER={account} TRIGGER', 1))
                self.assertTrue(check_restore(config, user, host)['passed'])

                db.execute('DROP TRIGGER protect_budgets_update')
                altered = definitions[0].replace('Documento emitido protegido', 'Protección activa')
                db.execute(altered.replace('CREATE TRIGGER', f'CREATE DEFINER={account} TRIGGER', 1))
                db.execute('DROP TRIGGER protect_pdf_delete')
                result = check_restore(config, user, host)
                self.assertEqual(result['altered_triggers'], ['protect_budgets_update'])
                self.assertEqual(result['missing_triggers'], ['protect_pdf_delete'])
                self.assertFalse(result['passed'])
            finally:
                db.execute(f'DROP USER {account}')
