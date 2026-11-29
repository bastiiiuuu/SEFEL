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
