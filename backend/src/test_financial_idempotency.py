import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from core import PROJECT_STATES, Store
from financial_idempotency import FinancialKeyConflict
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate


class FinancialIdempotencyCases:
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'source.sqlite3'
        self.key = secrets.token_urlsafe(24)
        with closing(Store(self.path)) as source:
            with source.db:
                for account, role in (('manager', 'Cargo Mayor'), ('second', 'Cargo Mayor'),
                                      ('terrain', 'Jefe de Terreno')):
                    source.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                      (account, b'0', b'0', 1000, role))
            source.actor = 'manager'
            source.seed_demo()
            projects = []
            for label in ('Obra A', 'Obra B'):
                bid = source.save_budget(None, '2026-12-01', label, 'Cliente sintético')
                source.add_line(bid, source.items()[0]['id'], '1')
                source.issue(bid)
                source.document_bytes(bid, b'%PDF-canonical-audit')
                source.mark_sent(bid)
                project = source.projects()[0]['id']
                source.advance_project(project, PROJECT_STATES[1])
                projects.append(project)
            self.pid, self.other_pid = projects
            with source.db:
                source.db.execute('INSERT INTO project_assignments VALUES(?,?)', (self.pid, 'terrain'))
        self.prepare_storage()

    def connect(self, actor='manager'):
        store = self.open_store()
        store.actor = actor
        return closing(store)

    def expense(self, store, key=None, amount='15.23', description='Compra sintética', pid=None):
        return store.add_expense_once(self.key if key is None else key, self.pid if pid is None else pid,
                                      'Material', '2026-12-02', description, amount)

    def test_normalized_retry_reuses_ids_and_distinct_keys_allow_legitimate_entries(self):
        with self.connect() as store:
            expense_id = self.expense(store)
            commitment_id = store.add_commitment_once(self.key, self.pid, 'Material', 'Reserva', '100')
            revision = store.db.execute('SELECT MAX(id) AS last_id FROM audit').fetchone()['last_id']
        with self.connect() as store:
            self.assertEqual(self.expense(store, amount='15,2300', description=' Compra sintética '), expense_id)
            self.assertEqual(store.add_commitment_once(self.key, self.pid, 'Material', ' Reserva ', '100.00'),
                             commitment_id)
            self.assertEqual(store.db.execute('SELECT MAX(id) AS last_id FROM audit').fetchone()['last_id'], revision)
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('15.23'))
            self.assertEqual(store.commitments(self.pid)[0]['outstanding'], Decimal('100'))
            rows = store.rows('SELECT * FROM financial_idempotency')
            self.assertEqual({row['key_sha256'] for row in rows}, {hashlib.sha256(self.key.encode()).hexdigest()})
            self.assertNotIn(self.key, json.dumps(rows))
            second = self.expense(store, key=secrets.token_urlsafe(24))
            self.assertNotEqual(second, expense_id)
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('30.46'))

    def test_key_conflicts_are_scoped_by_account_and_operation_and_recheck_access(self):
        with self.connect('terrain') as store:
            expense_id = self.expense(store)
            for values in ({'amount': '15.24'}, {'description': 'Otro movimiento'}):
                with self.assertRaises(FinancialKeyConflict):
                    self.expense(store, **values)
            with self.assertRaises(PermissionError):
                self.expense(store, pid=self.other_pid)
        with self.connect() as store:
            manager_expense = self.expense(store)
            self.assertNotEqual(manager_expense, expense_id)
            with self.assertRaises(FinancialKeyConflict):
                self.expense(store, pid=self.other_pid)
            with store.db:
                store.db.execute('DELETE FROM project_assignments WHERE account=? AND project_id=?', ('terrain', self.pid))
        with self.connect('terrain') as store:
            with self.assertRaises(PermissionError):
                self.expense(store)

    def test_corrupt_confirmation_cannot_return_a_different_expense_or_commitment(self):
        with self.connect() as store:
            self.expense(store)
            other_expense = self.expense(store, key=secrets.token_urlsafe(24), amount='18')
            store.add_commitment_once(self.key, self.pid, 'Material', 'Reserva', '100')
            other_commitment = store.add_commitment_once(secrets.token_urlsafe(24), self.pid, 'Material', 'Reserva', '150')
            key_hash = hashlib.sha256(self.key.encode()).hexdigest()
            with store.db:
                for operation, identifier in (('add_expense', other_expense), ('add_commitment', other_commitment)):
                    store.db.execute('UPDATE financial_idempotency SET result_id=? WHERE operation=? AND key_sha256=?',
                                     (identifier, operation, key_hash))
            before = store.cost_summary(self.pid)
            with self.assertRaisesRegex(ValueError, 'confirmación financiera'):
                self.expense(store)
            with self.assertRaisesRegex(ValueError, 'confirmación financiera'):
                store.add_commitment_once(self.key, self.pid, 'Material', 'Reserva', '100')
            self.assertEqual(store.cost_summary(self.pid), before)
            self.assertEqual(len(store.expenses(self.pid)), 2)
            self.assertEqual(len(store.commitments(self.pid)), 2)

    def test_same_key_on_two_connections_records_only_one_financial_write(self):
        barrier = Barrier(2)

        def create():
            barrier.wait(timeout=10)
            with self.connect() as store:
                return self.expense(store)

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(create), pool.submit(create)
            self.assertEqual(first.result(), second.result())
        with self.connect() as store:
            self.assertEqual(len(store.expenses(self.pid)), 1)
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('15.23'))
            self.assertEqual(len(store.rows('SELECT * FROM financial_idempotency')), 1)

    def test_failure_rolls_back_key_and_expense_and_finalized_project_can_replay(self):
        with self.connect() as store:
            with patch.object(store, 'event', side_effect=RuntimeError('Fallo sintético tras crear el gasto')):
                with self.assertRaises(RuntimeError):
                    self.expense(store)
            self.assertEqual(store.expenses(self.pid), [])
            self.assertEqual(store.rows('SELECT * FROM financial_idempotency'), [])
            expense_id = self.expense(store)
            for state in PROJECT_STATES[2:]:
                store.advance_project(self.pid, state)
            self.assertEqual(self.expense(store), expense_id)
            with self.assertRaisesRegex(ValueError, 'solo lectura'):
                self.expense(store, key=secrets.token_urlsafe(24))
            self.assertEqual(len(store.expenses(self.pid)), 1)


class SQLiteFinancialIdempotencyTests(FinancialIdempotencyCases, unittest.TestCase):
    def prepare_storage(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('DROP TABLE financial_idempotency')

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaFinancialIdempotencyTests(FinancialIdempotencyCases, unittest.TestCase):
    def new_database(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        config['database'] = 'sefel_test_financial_key_' + secrets.token_hex(8)
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        return config

    def prepare_storage(self):
        self.config = self.new_database()
        migrate(self.path, self.config, self.root / 'migration.json')

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')

    def test_restore_rejects_confirmation_for_a_different_request_before_ddl(self):
        backup = self.root / 'confirmaciones.sqlite3'
        with self.connect() as store:
            commitment = store.add_commitment_once(self.key, self.pid, 'Material', 'Reserva', '100')
            arguments = (self.pid, 'Material', '2026-12-02', 'Compra sintética', '15.23', '', commitment)
            original = store.add_expense_once(self.key, *arguments)
            another = store.add_expense_once(secrets.token_urlsafe(24), *arguments[:4], '25.23', '', commitment)
            store.void_expense(self.pid, original, 'Anulación de ensayo')
            store.backup(backup)
        key_hash = hashlib.sha256(self.key.encode()).hexdigest()
        cases = (
            ('otro-gasto', 'UPDATE financial_idempotency SET result_id=?', another),
            ('sin-gasto', 'UPDATE financial_idempotency SET result_id=?', 2**62),
            ('huella-distinta', 'UPDATE financial_idempotency SET request_sha256=?', '0' * 64),
        )
        for name, statement, value in cases:
            with self.subTest(case=name):
                path = self.root / f'{name}.sqlite3'
                path.write_bytes(backup.read_bytes())
                with closing(sqlite3.connect(path)) as copy, copy:
                    copy.execute(statement + " WHERE operation='add_expense' AND key_sha256=?", (value, key_hash))
                target = self.new_database()
                report = self.root / f'{name}.json'
                with self.assertRaisesRegex(ValueError, 'confirmación financiera'):
                    migrate(path, target, report)
                self.assertFalse(report.exists())
                self.assertFalse(list(self.root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                with closing(Connection(target)) as db:
                    self.assertFalse(db.execute('SHOW TABLES').fetchall())

        target = self.new_database()
        migrate(backup, target, self.root / 'restaurado.json')
        with closing(MariaStore(target, self.root / 'cache-restaurada')) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.add_expense_once(self.key, *arguments), original)
            self.assertEqual(restored.add_commitment_once(self.key, self.pid, 'Material', 'Reserva', '100'),
                             commitment)
            self.assertEqual(restored.cost_summary(self.pid)[0]['actual'], Decimal('25.23'))

    def test_migration_and_restore_preserve_confirmation_and_cost(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE financial_idempotency')
            script = Path(__file__).resolve().parents[2] / 'database' / '011_financial_idempotency.sql'
            statement = script.read_text(encoding='utf-8')
            store.db.execute(statement)
            expense_id = self.expense(store)
            store.db.execute(statement)
            backup = self.root / 'backup.sqlite3'
            store.backup(backup)
        with closing(Store(backup)) as restored:
            restored.actor = 'manager'
            self.assertEqual(self.expense(restored), expense_id)
            self.assertEqual(restored.cost_summary(self.pid)[0]['actual'], Decimal('15.23'))
