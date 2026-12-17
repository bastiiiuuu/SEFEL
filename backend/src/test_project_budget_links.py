import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core import Store


class ProjectBudgetLinkTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.directory.name) / 'data.sqlite')
        with patch('core.ITERATIONS', 1000):
            self.store.create_admin('owner', 'test-password-2026')
        self.store.login('owner', 'test-password-2026')
        self.store.seed_demo()
        base = self.store.save_budget('BASE', '2026-12-01', 'Obra', 'Cliente')
        self.store.add_line(base, self.store.items()[0]['id'], '2')
        self.store.issue(base)
        self.store.document_bytes(base, b'%PDF-base')
        self.store.mark_sent(base)
        self.project = self.store.projects()[0]['id']
        self.extra = self.store.save_budget('EXTRA', '2026-12-01', 'Otra', 'Cliente')
        self.store.add_line(self.extra, self.store.items()[0]['id'], '3')
        self.store.issue(self.extra)
        self.store.document_bytes(self.extra, b'%PDF-extra')

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_extra_is_informational_and_preserves_emitted_documents(self):
        before = self.store.cost_summary(self.project)
        self.assertEqual(self.store.link_project_budget(self.project, self.extra),
                         {'linked': True, 'financial_effect': False})
        self.assertEqual(self.store.link_project_budget(self.project, self.extra)['linked'], True)
        self.assertEqual(self.store.cost_summary(self.project), before)
        self.assertEqual(self.store.document_bytes(self.extra), b'%PDF-extra')
        self.assertEqual(self.store.project_budget_links(self.project)[0]['id'], self.extra)
        with self.assertRaises(ValueError):
            self.store.mark_sent(self.extra)

    def test_rejects_base_and_invalid_ids(self):
        base = self.store.projects()[0]['budget_id']
        with self.assertRaises(ValueError):
            self.store.link_project_budget(self.project, base)
        with self.assertRaises(ValueError):
            self.store.link_project_budget(self.project, -1)

    def test_additional_budget_can_be_linked_while_base_is_a_draft(self):
        pid = self.store.create_project('Obra en elaboración')
        base = self.store.save_budget('BASE-DRAFT', '2026-12-01', 'Obra en elaboración', 'Cliente')
        self.store.assign_project_budget(pid, base)
        before = self.store.cost_summary(pid)
        self.assertFalse(self.store.link_project_budget(pid, self.extra)['financial_effect'])
        self.assertEqual(self.store.cost_summary(pid), before)
        self.assertEqual(self.store.cost_project(pid)['budget_id'], base)
        self.assertEqual(self.store.project_budget_links(pid)[0]['id'], self.extra)
        self.assertEqual(self.store.document_bytes(self.extra), b'%PDF-extra')

    def test_additional_budget_requires_base_and_rejects_finished_project(self):
        empty = self.store.create_project('Obra sin presupuesto')
        with self.assertRaisesRegex(ValueError, 'presupuesto base'):
            self.store.link_project_budget(empty, self.extra)
        with self.store.db:
            self.store.db.execute("UPDATE projects SET state='Proyecto Finalizado' WHERE id=?", (self.project,))
        with self.assertRaisesRegex(ValueError, 'solo lectura'):
            self.store.link_project_budget(self.project, self.extra)

    def test_same_budget_cannot_link_to_two_projects(self):
        other = self.store.save_budget('OTHER', '2026-12-01', 'Otra obra', 'Cliente')
        self.store.add_line(other, self.store.items()[0]['id'], '1')
        self.store.issue(other)
        self.store.document_bytes(other, b'%PDF-other')
        self.store.mark_sent(other)
        second = next(p['id'] for p in self.store.projects() if p['budget_id'] == other)
        self.store.link_project_budget(self.project, self.extra)
        with self.assertRaises(ValueError):
            self.store.link_project_budget(second, self.extra)

    def test_revision_of_base_cannot_link_to_another_project(self):
        base = self.store.projects()[0]['budget_id']
        revision = self.store.create_budget_revision(base, '2026-12-02')
        other = self.store.save_budget('OTHER-REV', '2026-12-01', 'Otra obra', 'Cliente')
        self.store.add_line(other, self.store.items()[0]['id'], '1')
        self.store.issue(other)
        self.store.document_bytes(other, b'%PDF-other')
        self.store.mark_sent(other)
        second = next(p['id'] for p in self.store.projects() if p['budget_id'] == other)
        with self.assertRaises(ValueError):
            self.store.link_project_budget(second, revision)

    def test_revision_of_additional_budget_cannot_be_base_elsewhere(self):
        self.store.link_project_budget(self.project, self.extra)
        revision = self.store.create_budget_revision(self.extra, '2026-12-02')
        second = self.store.create_project('Otra obra')
        with self.assertRaises(ValueError):
            self.store.assign_project_budget(second, revision)
        self.assertIsNone(next(p for p in self.store.projects() if p['id'] == second)['budget_id'])

    def test_revision_of_additional_budget_cannot_create_new_project(self):
        self.store.link_project_budget(self.project, self.extra)
        revision = self.store.create_budget_revision(self.extra, '2026-12-02')
        self.store.issue(revision)
        self.store.document_bytes(revision, b'%PDF-revision')
        with self.assertRaises(ValueError):
            self.store.mark_sent(revision)
        self.assertEqual(len(self.store.projects()), 1)

    def test_snapshot_detects_family_split_across_project_links(self):
        from issued_snapshot_validation import budget_revision_integrity_counts
        from migrate_to_maria import validate_snapshot_domain
        self.store.link_project_budget(self.project, self.extra)
        revision = self.store.create_budget_revision(self.extra, '2026-12-02')
        second = self.store.create_project('Otra obra')
        with self.store.db:
            self.store.db.execute('INSERT INTO project_budget_links(project_id,budget_id) VALUES(?,?)', (second, revision))
        self.assertEqual(budget_revision_integrity_counts(self.store.db)['multiple_projects_in_budget_family'], 1)
        with self.assertRaises(ValueError):
            validate_snapshot_domain(self.store.db)

    def test_snapshot_allows_same_family_in_one_project(self):
        from issued_snapshot_validation import budget_revision_integrity_counts
        from migrate_to_maria import validate_snapshot_domain
        self.store.link_project_budget(self.project, self.extra)
        revision = self.store.create_budget_revision(self.extra, '2026-12-02')
        self.store.link_project_budget(self.project, revision)
        self.assertEqual(budget_revision_integrity_counts(self.store.db)['multiple_projects_in_budget_family'], 0)
        validate_snapshot_domain(self.store.db)

    def test_concurrent_idempotent_links(self):
        path = self.store.path
        barrier = threading.Barrier(2)
        outcomes = []

        def run():
            store = Store(path)
            try:
                store.actor = 'owner'
                barrier.wait(timeout=5)
                outcomes.append(store.link_project_budget(self.project, self.extra))
            except Exception as exc:
                outcomes.append(exc)
            finally:
                store.close()

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(outcomes, [{'linked': True, 'financial_effect': False}] * 2)
        self.assertEqual(len(self.store.project_budget_links(self.project)), 1)

    def test_site_worker_cannot_read_unassigned_or_write(self):
        with self.store.db:
            self.store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                  ('site', b'0', b'0', 1000, 'Jefe de Terreno'))
        self.store.actor = 'site'
        with self.assertRaises(PermissionError):
            self.store.project_budget_links(self.project)
        with self.assertRaises(PermissionError):
            self.store.link_project_budget(self.project, self.extra)

    def test_budget_project_returns_base_and_additional_without_leaking_unassigned(self):
        base = self.store.projects()[0]['budget_id']
        expected = {'id': self.project, 'project_code': f'OBR-{self.project:06d}'}
        self.assertEqual(self.store.budget_project(base), expected)
        self.assertIsNone(self.store.budget_project(self.extra))
        self.store.link_project_budget(self.project, self.extra)
        self.assertEqual(self.store.budget_project(self.extra), expected)
        with self.store.db:
            self.store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                  ('site', b'0', b'0', 1000, 'Jefe de Terreno'))
        self.store.actor = 'site'
        self.assertIsNone(self.store.budget_project(self.extra))

    def test_site_worker_can_only_read_links_for_assigned_project(self):
        self.store.link_project_budget(self.project, self.extra)
        with self.store.db:
            self.store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                  ('site', b'0', b'0', 1000, 'Jefe de Terreno'))
            self.store.db.execute('INSERT INTO project_assignments(project_id,account) VALUES(?,?)',
                                  (self.project, 'site'))
        self.store.actor = 'site'
        self.assertEqual(self.store.project_budget_links(self.project)[0]['id'], self.extra)
        self.assertEqual(self.store.budget_project(self.extra)['id'], self.project)
        with self.assertRaises(PermissionError):
            self.store.link_project_budget(self.project, self.extra)
        with self.store.db:
            self.store.db.execute('DELETE FROM project_assignments WHERE project_id=? AND account=?',
                                  (self.project, 'site'))
        self.assertIsNone(self.store.budget_project(self.extra))
        with self.assertRaises(PermissionError):
            self.store.project_budget_links(self.project)
