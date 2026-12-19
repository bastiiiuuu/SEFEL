import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal, localcontext
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch

from core import PROJECT_STATES, Store
from maria_store import Connection, MariaStore
from migrate_to_maria import migrate


class ExpenseReviewCases:
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / 'source.sqlite3'
        with closing(Store(self.path)) as source:
            with source.db:
                for account, role in (('manager', 'Cargo Mayor'), ('reviewer', 'Cargo Mayor'),
                                      ('terrain', 'Jefe de Terreno'), ('other_terrain', 'Jefe de Terreno'),
                                      ('technical', 'Administrador')):
                    source.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                      (account, b'0', b'0', 1000, role))
            with source.db:
                source.db.execute('INSERT INTO installation_owner(id,account) VALUES(1,?)', ('manager',))
            source.actor = 'manager'
            source.seed_demo()
            projects = []
            for label in ('Obra A', 'Obra B'):
                bid = source.save_budget(None, '2026-12-01', label, 'Cliente sintético')
                source.add_line(bid, source.items()[0]['id'], '1')
                source.issue(bid)
                source.document_bytes(bid, b'%PDF-canonical-audit')
                source.mark_sent(bid)
                pid = source.projects()[0]['id']
                source.advance_project(pid, PROJECT_STATES[1])
                projects.append(pid)
            self.pid, self.other_pid = projects
            with source.db:
                source.db.execute('INSERT INTO project_assignments VALUES(?,?)', (self.pid, 'terrain'))
                source.db.execute('INSERT INTO project_assignments VALUES(?,?)', (self.pid, 'other_terrain'))
            self.legacy = source.add_expense(self.pid, 'Material', '2026-12-01', 'Histórico', '4.25')
        self.prepare_storage()

    def connect(self, actor='manager'):
        store = self.open_store()
        store.actor = actor
        return closing(store)

    def submit(self, store, amount='15.23', commitment_id=None):
        saved_actor = store.actor
        store.actor = 'terrain'
        try:
            return store.add_expense(self.pid, 'Material', '2026-12-02', 'Compra sintética', amount,
                                     commitment_id=commitment_id)
        finally:
            store.actor = saved_actor

    def status(self, store, expense_id):
        return next(row for row in store.expenses(self.pid) if row['id'] == expense_id)

    def test_commitment_payment_totals_use_one_project_query(self):
        with self.connect() as store:
            first = store.add_commitment(self.pid, 'Material', 'Reserva A', '100')
            second = store.add_commitment(self.pid, 'Material', 'Reserva B', '80')
            other = store.add_commitment(self.other_pid, 'Material', 'Otra obra', '60')

            for amount in ('15.23', '0.01'):
                store.add_expense(self.pid, 'Material', '2026-12-03', 'Pago', amount, commitment_id=first)
            pending = self.submit(store, '10', first)
            rejected = self.submit(store, '20', first)
            store.review_expense(self.pid, rejected, 'rechazado', 'Sin comprobante')
            self.assertEqual(self.status(store, pending)['review_status'], 'pendiente')
            canceled = store.add_expense(self.pid, 'Material', '2026-12-03', 'Pago anulado', '5',
                                         commitment_id=first)
            store.void_expense(self.pid, canceled, 'Anulación de ensayo')
            approved = self.submit(store, '0.03', second)
            store.review_expense(self.pid, approved, 'aprobado')
            store.close_commitment(self.pid, second, 'Contrato cerrado')
            store.add_expense(self.other_pid, 'Material', '2026-12-03', 'Pago ajeno', '50', commitment_id=other)

            monitored = Mock(wraps=store.db)
            with patch.object(store, 'db', monitored):
                summaries = store.commitments(self.pid)
            queries = [call.args[0] for call in monitored.execute.call_args_list
                       if 'JOIN expense_commitments' in call.args[0]]
            self.assertEqual(len(queries), 1)
            self.assertEqual([(row['id'], row['paid'], row['outstanding']) for row in summaries],
                             [(first, Decimal('15.24'), Decimal('84.76')),
                              (second, Decimal('0.03'), Decimal('0'))])

    def test_financial_summaries_preserve_cents_under_a_reduced_decimal_context(self):
        with self.connect() as store:
            commitment = store.add_commitment(self.pid, 'Material', 'Reserva principal', '10000.12')
            store.add_commitment(self.pid, 'Material', 'Reserva menor', '0.02')
            for value in ('1234.56', '0.07'):
                store.add_expense(self.pid, 'Material', '2026-12-03', 'Pago sintético', value,
                                  commitment_id=commitment)

            with localcontext() as context:
                context.prec = 5
                primary = next(row for row in store.commitments(self.pid) if row['id'] == commitment)
                summary = next(row for row in store.cost_summary(self.pid) if row['category'] == 'Material')
                dashboard = store.active_project_financials()

            self.assertEqual(primary['paid'], Decimal('1234.63'))
            self.assertEqual(primary['outstanding'], Decimal('8765.49'))
            self.assertEqual(summary['actual'], Decimal('1238.88'))
            self.assertEqual(summary['committed'], Decimal('8765.51'))
            self.assertEqual(dashboard['actual'], summary['actual'])
            self.assertEqual(dashboard['committed'], summary['committed'])

    def test_dashboard_batches_authorized_projects_and_matches_each_cost_summary(self):
        with self.connect() as store:
            first = store.add_commitment(self.pid, 'Material', 'Primera reserva', '10.13')
            other = store.add_commitment(self.other_pid, 'Material', 'Reserva de otra obra', '20.15')
            store.add_expense(self.pid, 'Material', '2026-12-03', 'Primer pago', '1.05', commitment_id=first)
            store.add_expense(self.other_pid, 'Material', '2026-12-03', 'Otro pago', '5.29', commitment_id=other)
            self.submit(store, '0.99', first)
            per_project = {pid: store.cost_summary(pid) for pid in (self.pid, self.other_pid)}
            query_log = Mock(wraps=store.db)
            with patch.object(store, 'db', query_log):
                totals = store.active_project_financials()
            self.assertEqual(totals['active_projects'], 2)
            keys = ('planned', 'actual', 'committed', 'balance', 'available')
            self.assertEqual({key: totals[key] for key in keys},
                             {key: sum(row[key] for rows in per_project.values() for row in rows) for key in keys})
            statements = [call.args[0] for call in query_log.execute.call_args_list]
            for fragment in ('FROM project_allocations', 'FROM project_expenses e', 'FROM project_commitments c'):
                self.assertEqual(sum(fragment in statement for statement in statements), 1, fragment)

        with self.connect('terrain') as store:
            totals = store.active_project_financials()
            self.assertEqual(totals['active_projects'], 1)
            self.assertEqual({key: totals[key] for key in keys},
                             {key: sum(row[key] for row in per_project[self.pid]) for key in keys})

    def test_pending_rejected_and_approved_values_in_project_and_dashboard(self):
        with self.connect() as store:
            legacy = self.status(store, self.legacy)
            self.assertEqual(legacy['review_status'], 'registrado')
            self.assertIsNone(legacy['reviewed_by'])
            first = self.submit(store)
            second = self.submit(store, '9.77')
            self.assertEqual(self.status(store, first)['review_status'], 'pendiente')
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('4.25'))
            self.assertEqual(store.active_project_financials()['actual'], Decimal('4.25'))
            result = store.review_expense(self.pid, first, 'aprobado', 'Respaldo revisado')
            self.assertEqual(result['reviewed_by'], 'manager')
            self.assertTrue(result['reviewed_at'])
            store.review_expense(self.pid, second, 'rechazado', 'Comprobante incorrecto')
            rejected = self.status(store, second)
            self.assertEqual((rejected['review_status'], rejected['review_reason']),
                             ('rechazado', 'Comprobante incorrecto'))
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('19.48'))
            self.assertEqual(store.active_project_financials()['actual'], Decimal('19.48'))
            for statement in ("UPDATE expense_reviews SET reason='Cambio' WHERE expense_id=?",
                              'DELETE FROM expense_reviews WHERE expense_id=?'):
                with self.assertRaisesRegex((ValueError, sqlite3.IntegrityError), 'inmutable'), store.db:
                    store.db.execute(statement, (first,))
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('19.48'))

    def test_roles_scope_own_approval_and_withdrawing_only_own_pending(self):
        with self.connect() as store:
            first = self.submit(store)
            other = self.submit(store)
            for account in ('terrain', 'technical'):
                store.actor = account
                with self.assertRaises(PermissionError):
                    store.review_expense(self.pid, first, 'aprobado')
            store.actor = 'other_terrain'
            with self.assertRaises(PermissionError):
                store.void_expense(self.pid, first, 'Retiro de otra cuenta')
            store.actor = 'terrain'
            store.void_expense(self.pid, other, 'Retiro propio')
            self.assertEqual(self.status(store, other)['review_status'], 'anulado')
            store.actor = 'manager'
            with self.assertRaises(ValueError):
                store.review_expense(self.other_pid, first, 'aprobado')
            with self.assertRaisesRegex(ValueError, 'ya no está pendiente'):
                store.review_expense(self.pid, other, 'aprobado')
            with store.db:
                store.db.execute("UPDATE users SET role='Cargo Mayor' WHERE name='terrain'")
            store.actor = 'terrain'
            with self.assertRaisesRegex(PermissionError, 'cuenta distinta'):
                store.review_expense(self.pid, first, 'aprobado')
            store.actor = 'reviewer'
            store.review_expense(self.pid, first, 'aprobado')
            with store.db:
                store.db.execute("UPDATE users SET role='Jefe de Terreno' WHERE name='terrain'")
            store.actor = 'terrain'
            with self.assertRaises(PermissionError):
                store.void_expense(self.pid, first, 'Una aprobación previa')

    def test_concurrent_reviews_do_not_overpay_or_post_the_same_expense_twice(self):
        with self.connect() as store:
            commitment = store.add_commitment(self.pid, 'Material', 'Compra comprometida', '100')
            pending = [self.submit(store, '60', commitment), self.submit(store, '60', commitment)]
            row, = store.commitments(self.pid)
            self.assertEqual((row['paid'], row['outstanding']), (Decimal('0'), Decimal('100')))
        barrier = Barrier(2)

        def review(account, expense):
            barrier.wait(timeout=10)
            with self.connect(account) as store:
                try:
                    store.review_expense(self.pid, expense, 'aprobado')
                    return expense
                except ValueError as error:
                    if 'supera el compromiso' not in str(error):
                        raise
                    return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(review, ('manager', 'reviewer'), pending))
        self.assertEqual(results.count(None), 1)
        approved = next(expense for expense in results if expense is not None)
        with self.connect() as store:
            with self.assertRaisesRegex(ValueError, 'ya no está pendiente'):
                store.review_expense(self.pid, approved, 'aprobado')
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('64.25'))
            row, = store.commitments(self.pid)
            self.assertEqual((row['paid'], row['outstanding']), (Decimal('60'), Decimal('40')))
            self.assertEqual(sum(self.status(store, expense)['review_status'] == 'pendiente'
                                 for expense in pending), 1)

    def test_closed_commitment_failed_audit_and_project_finalization(self):
        with self.connect() as store:
            commitment = store.add_commitment(self.pid, 'Material', 'Compra comprometida', '100')
            linked = self.submit(store, '25', commitment)
            store.close_commitment(self.pid, commitment, 'Cierre sintético')
            with self.assertRaisesRegex(ValueError, 'compromiso abierto'):
                store.review_expense(self.pid, linked, 'aprobado')
            store.review_expense(self.pid, linked, 'rechazado', 'Compromiso cerrado')
            independent = self.submit(store)
            with patch.object(store, 'event', side_effect=RuntimeError('Falla de auditoría sintética')):
                with self.assertRaises(RuntimeError):
                    store.review_expense(self.pid, independent, 'aprobado')
            self.assertEqual(self.status(store, independent)['review_status'], 'pendiente')
            store.advance_project(self.pid, PROJECT_STATES[2])
            with self.assertRaisesRegex(ValueError, 'Resuelve los gastos pendientes'):
                store.advance_project(self.pid, PROJECT_STATES[-1])
            store.review_expense(self.pid, independent, 'rechazado', 'Gasto de ensayo')
            store.advance_project(self.pid, PROJECT_STATES[-1])
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('4.25'))


class SQLiteExpenseReviewTests(ExpenseReviewCases, unittest.TestCase):
    def prepare_storage(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('DROP TABLE expense_reviews')

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaExpenseReviewTests(ExpenseReviewCases, unittest.TestCase):
    def new_database(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_expense_review_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'expense_review', token)
        return config

    def prepare_storage(self):
        self.config = self.new_database()
        migrate(self.path, self.config, self.root / 'migration.json')

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')

    def test_http_review_uses_mariadb_and_preserves_authorization(self):
        from fastapi.testclient import TestClient
        from api_server import create_app
        from workers import password_material

        with self.connect() as store:
            with patch('core.ITERATIONS', 1000):
                salt, digest, iterations = password_material('synthetic-password-2026')
            with store.db:
                store.db.execute("UPDATE users SET salt=?,digest=?,iterations=? WHERE name IN ('manager','terrain','technical')",
                                 (salt, digest, iterations))
            pending = self.submit(store)
        app = create_app(self.path, self.root / 'api-sessions.sqlite3',
                         store_factory=lambda: self.open_store(), trusted_hosts=('testserver',))
        with TestClient(app) as client:
            def login(name):
                response = client.post('/v1/login', json={'name':name, 'password':'synthetic-password-2026'})
                self.assertEqual(response.status_code, 200, response.text)
                return {'Authorization':'Bearer ' + response.json()['token']}
            manager, terrain, technical = login('manager'), login('terrain'), login('technical')
            def review(headers, revision):
                return client.post('/v1/call', headers={**headers, 'If-Match':revision},
                                   json={'method':'review_expense','args':[self.pid,pending,'aprobado']})
            def revision(headers):
                return client.post('/v1/call', headers=headers, json={'method':'role'}).headers['X-SEFEL-Revision']
            self.assertEqual(review(terrain, revision(terrain)).status_code, 403)
            self.assertEqual(review(technical, revision(technical)).status_code, 403)
            self.assertEqual(review(manager, 'outdated').status_code, 409)
            accepted = review(manager, revision(manager))
            self.assertEqual(accepted.status_code, 200, accepted.text)
            self.assertEqual(review(manager, revision(manager)).status_code, 422)
        with self.connect() as store:
            self.assertEqual(self.status(store, pending)['review_status'], 'aprobado')
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('19.48'))

    def test_restore_rejects_invalid_review_transitions_without_creating_tables(self):
        backup = self.root / 'revisiones.sqlite3'
        with self.connect() as store:
            approved = self.submit(store, '25')
            rejected = self.submit(store, '35')
            pending = self.submit(store, '50')
            store.review_expense(self.pid, approved, 'aprobado')
            store.review_expense(self.pid, rejected, 'rechazado', 'Comprobante incorrecto')
            with store.db:
                store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (self.other_pid, 'terrain'))
            store.actor = 'terrain'
            withdrawn = store.add_expense(self.other_pid, 'Material', '2026-12-02', 'Retiro de ensayo', '10')
            store.void_expense(self.other_pid, withdrawn, 'Retiro de ensayo')
            store.actor = 'manager'
            for state in PROJECT_STATES[2:]:
                store.advance_project(self.other_pid, state)
            store.backup(backup)

        cases = (
            ('self-review', 'misma cuenta', "UPDATE expense_reviews SET reviewed_by='terrain' WHERE expense_id=?",
             (approved,)),
            ('without-reviewer', 'responsable', "UPDATE expense_reviews SET reviewed_by='' WHERE expense_id=?",
             (approved,)),
            ('without-reason', 'motivo', "UPDATE expense_reviews SET reason=' ' WHERE expense_id=?", (rejected,)),
            ('open-review', 'pendiente en un proyecto finalizado', 'UPDATE projects SET state=? WHERE id=?',
             (PROJECT_STATES[-1], self.pid)),
            ('voided-rejection', 'rechazado y anulado',
             "UPDATE project_expenses SET void_reason='Ensayo',voided_at='2026-12-05T00:00:00+00:00' WHERE id=?",
             (rejected,)),
        )
        for name, diagnostic, statement, values in cases:
            with self.subTest(case=name):
                path = self.root / f'{name}.sqlite3'
                path.write_bytes(backup.read_bytes())
                with closing(sqlite3.connect(path)) as invalid, invalid:
                    invalid.execute('DROP TRIGGER keep_expense_review_update')
                    invalid.execute(statement, values)
                original_bytes = path.read_bytes()
                target = self.new_database()
                report = self.root / f'{name}.json'
                with self.assertRaisesRegex(ValueError, diagnostic):
                    migrate(path, target, report)
                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertFalse(report.exists())
                self.assertFalse(list(self.root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                with closing(Connection(target)) as db:
                    self.assertFalse(db.execute('SHOW TABLES').fetchall())

        target = self.new_database()
        migrate(backup, target, self.root / 'restored.json')
        with closing(MariaStore(target, self.root / 'restored-cache')) as store:
            store.actor = 'manager'
            self.assertEqual(self.status(store, approved)['review_status'], 'aprobado')
            self.assertEqual(self.status(store, rejected)['review_status'], 'rechazado')
            self.assertEqual(self.status(store, pending)['review_status'], 'pendiente')
            self.assertEqual(store.expenses(self.other_pid)[0]['review_status'], 'anulado')
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('29.25'))
            self.assertEqual(store.cost_summary(self.other_pid)[0]['actual'], Decimal('0'))

    def test_scheduled_restore_preserves_financial_and_project_history(self):
        from server_backup import backup
        from test_receipts import sample_image

        image = sample_image()
        with self.connect() as store:
            commitment = store.add_commitment(self.pid, 'Material', 'Reserva para recuperación', '100')
            store.add_expense(self.pid, 'Material', '2026-12-03', 'Pago histórico', '5.03',
                              commitment_id=commitment)
            approved = self.submit(store, '25.06', commitment)
            pending = self.submit(store, '7', commitment)
            receipt = store.add_expense_receipt(self.pid, approved, 'comprobante.png', image)
            store.review_expense(self.pid, approved, 'aprobado')

            budget = store.cost_project(self.pid)['budget_id']
            line, = store.lines(budget)
            observed = store.add_project_progress(self.pid, line['id'], '40.25', 'Avance de ensayo')
            store.add_project_log_entry(self.pid, 'Observación de recuperación')
            expected, = store.commitments(self.pid)
            self.assertEqual((expected['paid'], expected['outstanding']), (Decimal('30.09'), Decimal('69.91')))
            history = store.project_progress_history(self.pid, before_id=observed + 1)
            log = store.project_log(self.pid)
            pdf = store.document_bytes(budget)

        snapshot = backup(self.config, self.root / 'scheduled')
        target = self.new_database()
        migrate(snapshot, target, self.root / 'restore-scheduled.json')
        with closing(MariaStore(target, self.root / 'restored-cache')) as recovered:
            recovered.actor = 'manager'
            self.assertEqual(recovered.commitments(self.pid), [expected])
            self.assertEqual(self.status(recovered, approved)['review_status'], 'aprobado')
            self.assertEqual(self.status(recovered, pending)['review_status'], 'pendiente')
            self.assertEqual(recovered.expense_receipt(self.pid, approved, receipt)['content'], image)
            self.assertEqual(recovered.project_progress_history(self.pid, before_id=observed + 1), history)
            self.assertEqual(recovered.project_log(self.pid), log)
            self.assertEqual(recovered.document_bytes(budget), pdf)

    def test_reapply_migration_and_restore_pending_and_approved_costs(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE expense_reviews')
            script = Path(__file__).resolve().parents[2] / 'database' / '009_expense_reviews.sql'
            table, triggers = script.read_text(encoding='utf-8').split('DELIMITER //', 1)
            update, delete = triggers.split('DELIMITER ;', 1)
            statements = [table.strip().removesuffix(';'), update.strip().removesuffix('//'),
                          delete.strip().removesuffix(';')]
            for statement in statements:
                store.db.execute(statement)
            approved = self.submit(store, '25')
            pending = self.submit(store, '50')
            store.review_expense(self.pid, approved, 'aprobado')
            for statement in statements:
                store.db.execute(statement)
            backup = self.root / 'backup.sqlite3'
            store.backup(backup)
        with closing(Store(backup)) as store:
            store.actor = 'manager'
            self.assertEqual(self.status(store, pending)['review_status'], 'pendiente')
            self.assertEqual(self.status(store, approved)['review_status'], 'aprobado')
            self.assertEqual(store.cost_summary(self.pid)[0]['actual'], Decimal('29.25'))
