import hashlib
import secrets
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_snapshot import audit
from staging_backend import seed


class SnapshotAuditTests(unittest.TestCase):
    def test_read_only_audit_separates_corruption_from_permitted_states(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'snapshot.sqlite3'
            with closing(Store(path)) as store:
                accounts = {name: secrets.token_urlsafe(22) for name in
                            ('staging_admin', 'staging_owner', 'staging_site')}
                bid = seed(store, accounts)['budget_id']
                store.save_budget(None, '2026-01-02', 'Borrador vacío')
                store.issue(bid)
                other = store.save_budget(None, '2026-01-02', 'Documento por generar', 'Cliente')
                store.add_line(other, store.items()[0]['id'], '1')
                store.issue(other)

                before = hashlib.sha256(path.read_bytes()).hexdigest()
                initial = audit(path)
                self.assertEqual(initial['errors'], {})
                self.assertEqual(initial['observations']['draft_without_lines'], 1)
                self.assertEqual(initial['observations']['issued_pdf_absent'], 2)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

                with store.db:
                    store.db.execute('INSERT INTO customer_documents VALUES(?,?,?,?)',
                                     (bid, b'%PDF-fixture', 'bad-hash', '2026-01-02'))
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = audit(path)
            self.assertEqual(result['errors'], {'pdf_invalid': 1})
            self.assertEqual(result['observations']['issued_pdf_absent'], 1)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def _project_fixture(self, store):
        accounts = {name: secrets.token_urlsafe(22) for name in ('staging_admin', 'staging_owner', 'staging_site')}
        original = seed(store, accounts)['budget_id']
        store.issue(original)
        store.document_bytes(original, b'%PDF-fixture')
        store.mark_sent(original)
        pid = store.projects()[0]['id']
        store.advance_project(pid, 'Proyecto Aprobado')
        return original, pid

    def test_exact_legacy_payments_detect_overpaid_commitment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'legacy.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                cid = store.add_commitment(pid, 'Material', 'Reserva sintética', '0.30')
                store.add_expense(pid, 'Material', '2026-01-02', 'Primer abono', '0.10', commitment_id=cid)
                store.add_expense(pid, 'Material', '2026-01-02', 'Segundo abono', '0.20', commitment_id=cid)
                self.assertEqual(audit(path)['errors'], {})
                extra = store.add_expense(pid, 'Material', '2026-01-02', 'Exceso sintético', '0.01')
                with store.db:
                    store.db.execute('INSERT INTO expense_commitments VALUES(?,?)', (extra, cid))
            result = audit(path)
            self.assertEqual(result['errors'], {'commitment_overpaid': 1})
            self.assertEqual(result['checked_optional_groups'], [])

    def test_optional_domains_report_mismatches_without_reclassifying_a_pending_expense(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'optional.sqlite3'
            with closing(Store(path)) as store:
                original, pid = self._project_fixture(store)
                revised = store.save_budget(None, '2026-01-03', 'Corrección sintética', 'Cliente')
                store.add_line(revised, store.items()[0]['id'], '1')
                store.issue(revised)
                store.document_bytes(revised, b'%PDF-correccion-sintetica')
                cid = store.add_commitment(pid, 'Material', 'Reserva', '0.30')
                paid = store.add_expense(pid, 'Material', '2026-01-02', 'Reconocido', '0.30', commitment_id=cid)
                pending = store.add_expense(pid, 'Material', '2026-01-02', 'Por revisar', '0.10')
                content = b'archivo de ensayo'
                sha = hashlib.sha256(content).hexdigest()
                store.db.executescript('''
                    CREATE TABLE expense_reviews(expense_id INTEGER PRIMARY KEY,status TEXT,reviewed_by TEXT);
                    CREATE TABLE project_documents(id INTEGER PRIMARY KEY,size_bytes INTEGER,sha256 TEXT);
                    CREATE TABLE project_document_chunks(document_id INTEGER,part_number INTEGER,content BLOB);
                    CREATE TABLE expense_receipts(id INTEGER PRIMARY KEY,size_bytes INTEGER,sha256 TEXT);
                    CREATE TABLE expense_receipt_chunks(receipt_id INTEGER,part_number INTEGER,content BLOB);
                    CREATE TABLE budget_revisions(budget_id INTEGER PRIMARY KEY,parent_id INTEGER,root_id INTEGER);
                    CREATE TABLE supplier_price_offers(id INTEGER PRIMARY KEY,resource_id INTEGER,supplier_id INTEGER);
                    CREATE TABLE resource_price_changes(offer_id INTEGER,resource_id INTEGER,supplier_id INTEGER);
                    CREATE TABLE quote_validity_settings(days INTEGER);
                    CREATE TABLE budget_quote_validity(budget_id INTEGER,days INTEGER,valid_from TEXT,valid_until TEXT);
                    CREATE TABLE financial_idempotency(operation TEXT,result_id INTEGER,project_id INTEGER,account TEXT);
                ''')
                with store.db:
                    store.db.execute('INSERT INTO expense_commitments VALUES(?,?)', (pending, cid))
                    store.db.execute("INSERT INTO expense_reviews VALUES(?,'pendiente',NULL)", (pending,))
                    for table in ('project_documents', 'expense_receipts'):
                        store.db.execute(f'INSERT INTO {table} VALUES(1,?,?)', (len(content), sha))
                    for table in ('project_document_chunks', 'expense_receipt_chunks'):
                        store.db.execute(f'INSERT INTO {table} VALUES(1,0,?)', (content,))
                    store.db.execute('INSERT INTO budget_revisions VALUES(?,?,?)', (revised, original, original))
                    store.db.execute('INSERT INTO supplier_price_offers VALUES(1,1,1)')
                    store.db.execute('INSERT INTO resource_price_changes VALUES(1,1,1)')
                    store.db.execute('INSERT INTO quote_validity_settings VALUES(30)')
                    store.db.execute("INSERT INTO budget_quote_validity VALUES(?,2,'2028-02-28','2028-02-29')", (original,))
                    store.db.execute("INSERT INTO financial_idempotency VALUES('add_expense',?,?,?)",
                                     (paid, pid, store.actor))
                baseline = audit(path)
                self.assertEqual(baseline['errors'], {})
                self.assertEqual(baseline['observations']['expenses_awaiting_review'], 1)
                self.assertEqual(len(baseline['checked_optional_groups']), 7)

                store.mark_sent(revised)
                with store.db:
                    store.db.execute("UPDATE expense_reviews SET status='aprobado',reviewed_by=?", (store.actor,))
                    store.db.execute('UPDATE project_document_chunks SET part_number=1')
                    store.db.execute('UPDATE resource_price_changes SET supplier_id=2')
                    store.db.execute("UPDATE budget_quote_validity SET valid_until='2028-03-01'")
                    store.db.execute("UPDATE financial_idempotency SET account='otra-cuenta'")
                    store.db.execute('DROP TABLE expense_receipt_chunks')
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = audit(path)
            self.assertEqual(result['errors'], {'expense_receipts.missing_table': 1, 'commitment_overpaid': 1,
                'expense_review_same_author': 1, 'project_document_invalid': 1,
                'multiple_projects_in_budget_family': 1, 'supplier_price_change_mismatch': 1,
                'quote_validity_mismatch': 1, 'financial_confirmation_mismatch': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
