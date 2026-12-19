import hashlib
import io
import secrets
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from PIL import Image

from core import Store
from migrate_to_maria import validate_snapshot_domain

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_snapshot import audit
from staging_backend import seed


class SnapshotAuditTests(unittest.TestCase):
    def test_project_budget_findings_match_restore_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'projects.sqlite3'
            with closing(Store(path)) as store:
                original, project = self._project_fixture(store)
                additional = store.create_budget_revision(original, '2026-12-06')
                store.link_project_budget(project, additional)
                other_budget = store.save_budget(None, '2026-12-06', 'Otro presupuesto')
                other = store.create_project('Obra en elaboración')
                store.assign_project_budget(other, other_budget)
                unlinked = store.save_budget(None, '2026-12-06', 'Presupuesto sin asociar')
                empty = store.create_project('Proyecto sin presupuesto')
                store.create_project('Segundo proyecto sin presupuesto')
            self.assertEqual(audit(path)['errors'], {})
            with closing(sqlite3.connect(path)) as source:
                validate_snapshot_domain(source)

            changes = (
                ('multiple_projects_in_budget_family', 'más de un proyecto',
                 'UPDATE project_budget_links SET project_id=? WHERE budget_id=?', (other, additional)),
                ('project_budget_state_mismatch', 'estado .*presupuesto base',
                 "UPDATE projects SET state='Enviado a cliente' WHERE id=?", (empty,)),
                ('additional_budget_without_base', 'adicional .*sin presupuesto base',
                 'INSERT INTO project_budget_links(project_id,budget_id) VALUES(?,?)', (empty, unlinked)),
                ('budget_assigned_as_base_and_additional', 'base y adicional',
                 'INSERT INTO project_budget_links(project_id,budget_id) VALUES(?,?)', (project, original)),
            )
            for code, message, statement, values in changes:
                with self.subTest(code=code):
                    invalid = root / f'{code}.sqlite3'
                    invalid.write_bytes(path.read_bytes())
                    with closing(sqlite3.connect(invalid)) as source, source:
                        source.execute(statement, values)
                    before = invalid.read_bytes()
                    self.assertEqual(audit(invalid)['errors'], {code: 1})
                    with closing(sqlite3.connect(invalid.as_uri() + '?mode=ro', uri=True)) as source:
                        with self.assertRaisesRegex(ValueError, message):
                            validate_snapshot_domain(source)
                    self.assertEqual(invalid.read_bytes(), before)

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

    def test_reports_invalid_project_progress_before_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'progress.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                budget = store.cost_project(pid)['budget_id']
                line = store.db.execute('SELECT id FROM budget_lines WHERE budget_id=?', (budget,)).fetchone()['id']
                store.add_project_progress(pid, line, '20', 'Observación')
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    store.db.execute('DROP TRIGGER keep_project_progress_update')
                    store.db.execute("UPDATE project_progress_entries SET progress='101'")
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], {'project_progress_invalid': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_quote_validity_settings_are_checked_before_audit_reports_success(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'quote-settings.sqlite3'
            with closing(Store(path)) as store:
                self._project_fixture(store)
                store.set_quote_validity_days(30)
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    changed = store.db.execute('UPDATE quote_validity_settings SET days=4000000')
                    self.assertEqual(changed.rowcount, 1)
                self.assertEqual(store.db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], {'quote_validity_settings_invalid': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def _project_fixture(self, store):
        accounts = {name: secrets.token_urlsafe(22) for name in ('staging_admin', 'staging_owner', 'staging_site')}
        original = seed(store, accounts)['budget_id']
        with store.db:
            store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'staging_owner')")
        store.issue(original)
        store.document_bytes(original, b'%PDF-fixture')
        store.mark_sent(original)
        pid = store.projects()[0]['id']
        store.advance_project(pid, 'Proyecto Aprobado')
        return original, pid

    def test_counts_invalid_log_entries_without_modifying_the_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'project-log.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                store.add_project_log_entry(pid, 'Observación válida')
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    store.db.executemany(
                        'INSERT INTO project_log_entries(project_id,author,created_at,body) VALUES(?,?,?,?)',
                        [(pid, ' ', '2026-12-05T00:00:00+00:00', 'Observación'),
                         (pid, 'Responsable', '2026-02-30T00:00:00+00:00', 'Observación'),
                         (pid, 'Responsable', '2026-12-05T00:00:00+00:00', ' ')],
                    )
            before = hashlib.sha256(path.read_bytes()).digest()
            self.assertEqual(audit(path)['errors'], {'project_log_entry_invalid': 3})
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)

    def test_checks_legacy_log_entries_without_author_account(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'legacy-log.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                store.add_project_log_entry(pid, 'Observación histórica')
                with store.db:
                    store.db.execute('ALTER TABLE project_log_entries DROP COLUMN author_account')

            report = audit(path)
            self.assertIn('project_log', report['checked_optional_groups'])
            self.assertEqual(report['errors'], {})

    def test_reports_attachment_metadata_that_disagrees_with_the_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'document.sqlite3'
            with closing(Store(path)) as store, io.BytesIO() as image:
                _, pid = self._project_fixture(store)
                Image.new('RGB', (2, 2)).save(image, format='PNG')
                store.add_project_document(pid, 'documento.png', image.getvalue())
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    store.db.execute("UPDATE project_documents SET file_name='documento.pdf',media_type='application/pdf'")
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], {'project_document_invalid': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_reports_archived_pdf_and_project_associated_with_drafts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'draft-documents.sqlite3'
            with closing(Store(path)) as store:
                self._project_fixture(store)
                draft_pdf = store.save_budget(None, '2026-12-04', 'Borrador con PDF')
                draft_project = store.save_budget(None, '2026-12-04', 'Borrador con obra')
                payload = b'%PDF-fixture'
                with store.db:
                    store.db.execute('INSERT INTO customer_documents VALUES(?,?,?,?)',
                                     (draft_pdf, payload, hashlib.sha256(payload).hexdigest(), '2026-12-04'))
                    store.db.execute('INSERT INTO projects(budget_id,state,updated_at) VALUES(?,?,?)',
                                     (draft_project, 'Enviado a cliente', '2026-12-04'))
            expected = {'pdf_without_issued_budget': 1, 'project_without_issued_budget': 1}
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], expected)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_confirmation_audit_detects_a_different_result_in_the_same_project(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'confirmaciones.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                key = secrets.token_urlsafe(24)
                store.add_expense_once(key, pid, 'Material', '2026-12-05', 'Compra original', '10')
                another = store.add_expense(pid, 'Material', '2026-12-05', 'Compra distinta', '20')
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    store.db.execute('UPDATE financial_idempotency SET result_id=?', (another,))
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], {'financial_confirmation_mismatch': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_reports_pending_expense_in_finalized_project(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'review.sqlite3'
            with closing(Store(path)) as store:
                _, pid = self._project_fixture(store)
                with store.db:
                    store.db.execute('INSERT OR IGNORE INTO project_assignments VALUES(?,?)', (pid, 'staging_site'))
                store.actor = 'staging_site'
                store.add_expense(pid, 'Material', '2026-12-05', 'Pendiente de ensayo', '12')
                self.assertEqual(audit(path)['errors'], {})
                with store.db:
                    store.db.execute("UPDATE projects SET state='Proyecto Finalizado' WHERE id=?", (pid,))
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit(path)['errors'], {'expense_review_pending_on_finalized_project': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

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
                    store.db.execute('DROP TABLE expense_reviews')
            result = audit(path)
            self.assertEqual(result['errors'], {'commitment_overpaid': 1})
            self.assertNotIn('expense_reviews', result['checked_optional_groups'])

    def test_optional_domains_report_mismatches_without_reclassifying_a_pending_expense(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'optional.sqlite3'
            with closing(Store(path)) as store:
                original, pid = self._project_fixture(store)
                revised = store.create_budget_revision(original, '2026-01-03')
                store.issue_quote_with_validity(revised, '2028-02-28', store.quote_validity_days())
                store.document_bytes(revised, b'%PDF-correccion-sintetica')
                cid = store.add_commitment(pid, 'Material', 'Reserva', '0.30')
                with store.db:
                    store.db.execute('INSERT INTO project_assignments VALUES(?,?)', (pid, 'staging_site'))
                author = store.actor
                store.actor = 'staging_site'
                pending = store.add_expense(pid, 'Material', '2026-01-02', 'Por revisar', '0.10', commitment_id=cid)
                store.actor = author
                paid = store.add_expense_once('confirmacion-auditada', pid, 'Material', '2026-01-02',
                                              'Reconocido', '0.30', commitment_id=cid)
                with io.BytesIO() as image:
                    Image.new('RGB', (2, 2)).save(image, format='PNG')
                    content = image.getvalue()
                store.add_project_document(pid, 'documento.png', content)
                store.add_expense_receipt(pid, paid, 'comprobante.png', content)
                supplier = store.save_contact('Proveedor', None, 'Proveedor de ensayo')
                resource = store.resources()[0]
                offer = store.record_supplier_offer(resource['id'], supplier, 'ENSAYO', 'Fuente sintética',
                                                     '2026-01-02', '1', resource['unit'], '1', 'CLP', 'neto', '')
                change = store.apply_supplier_offer(resource['id'], offer, resource['unit'],
                                                   str(resource['price']), 'Verificar historial')
                baseline = audit(path)
                self.assertEqual(baseline['errors'], {})
                self.assertEqual(baseline['observations']['expenses_awaiting_review'], 1)
                self.assertEqual(set(baseline['checked_optional_groups']), {
                    'project_log', 'expense_receipts', 'project_documents', 'expense_reviews',
                    'budget_revisions', 'supplier_pricing', 'quote_validity', 'financial_idempotency',
                    'project_progress',
                })

                with store.db:
                    store.db.execute("INSERT INTO projects(budget_id,state,updated_at) VALUES(?,'Enviado a cliente',?)",
                                     (revised, '2026-01-03'))
                    store.db.execute("""UPDATE expense_reviews SET status='aprobado',reviewed_by=?,reviewed_at=?
                                      WHERE expense_id=?""", ('staging_site', '2026-01-03', pending))
                    store.db.execute('UPDATE project_document_chunks SET part_number=1')
                    # Represent corruption in the synthetic copy after testing the healthy schema.
                    store.db.execute('DROP TRIGGER keep_resource_price_changes_update')
                    store.db.execute('UPDATE resource_price_changes SET new_price=? WHERE id=?',
                                     ('9999', change))
                    store.db.execute('DROP TRIGGER keep_budget_validity_update')
                    store.db.execute("UPDATE budget_quote_validity SET valid_until=date(valid_until,'+1 day') WHERE budget_id=?",
                                     (revised,))
                    store.db.execute("UPDATE financial_idempotency SET account='staging_site'")
                    store.db.execute('DROP TABLE expense_receipt_chunks')
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = audit(path)
            self.assertEqual(result['errors'], {'expense_receipts.missing_table': 1, 'commitment_overpaid': 1,
                'expense_review_same_author': 1, 'project_document_invalid': 1,
                'multiple_projects_in_budget_family': 1, 'supplier_price_change_mismatch': 1,
                'quote_validity_mismatch': 1, 'financial_confirmation_mismatch': 1})
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
