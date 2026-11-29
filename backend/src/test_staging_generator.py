import secrets
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import closing
from pathlib import Path

from core import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from generate_staging_snapshot import populate


class StagingGeneratorTests(unittest.TestCase):
    def test_seed_reproduces_business_data(self):
        options = Namespace(seed=18, resources=5, items=3, budgets=2, contacts=2,
                            projects=1, users=3, components_per_apu=2, lines_per_budget=2)
        passwords = {name: secrets.token_urlsafe(25) for name in
                     ('fixture_admin', 'fixture_user_01', 'fixture_user_02')}
        with tempfile.TemporaryDirectory() as directory:
            signatures = []
            for index in range(2):
                path = Path(directory) / f'snapshot-{index}.sqlite3'
                with closing(Store(path)) as store:
                    populate(store, options, passwords)
                    self.assertEqual(len(store.resources()), 5)
                    self.assertEqual(len(store.items()), 3)
                    self.assertEqual(len(store.apus()), 3)
                    self.assertEqual(len(store.projects()), 1)
                    self.assertEqual(len(store.budgets()), 2)
                    signatures.append((store.resources(), store.lines(2), store.total(2)))
                    self.assertTrue(store.document_bytes(1).startswith(b'%PDF-'))
                    self.assertEqual(store.db.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(signatures[0], signatures[1])
