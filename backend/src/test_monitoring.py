import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_server import create_app
from core import Store


class MonitoringApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = Path(self.tmp.name) / 'data.sqlite3'
        self.state_path = Path(self.tmp.name) / 'state.sqlite3'
        store = Store(self.db_path)
        try:
            with patch('core.ITERATIONS', 1000):
                store.create_admin('admin', 'clave-ficticia-admin-2026')
                with store.db:
                    store.db.execute("UPDATE users SET role='Administrador' WHERE name='admin'")
                store.login('admin', 'clave-ficticia-admin-2026')
                store.create_account('mayor', 'clave-ficticia-mayor-2026', 'Cargo Mayor')
                store.create_account('terreno', 'clave-ficticia-terreno-26', 'Jefe de Terreno')
        finally:
            store.close()
        self.now = [10000.0]
        self.client = TestClient(
            create_app(self.db_path, self.state_path, clock=lambda: self.now[0]),
            base_url='http://localhost',
        )
        self.addCleanup(self.client.close)

    def login(self, name, password):
        resp = self.client.post('/v1/login', json={'name': name, 'password': password})
        self.assertEqual(resp.status_code, 200, resp.text)
        return {'Authorization': 'Bearer ' + resp.json()['token']}

    def test_system_metrics_permissions_and_absent_representation(self):
        self.assertEqual(
            self.client.post('/v1/call', json={'method': 'system_metrics'}).status_code,
            401,
        )
        mayor_h = self.login('mayor', 'clave-ficticia-mayor-2026')
        terreno_h = self.login('terreno', 'clave-ficticia-terreno-26')
        admin_h = self.login('admin', 'clave-ficticia-admin-2026')

        self.assertEqual(
            self.client.post('/v1/call', headers=mayor_h, json={'method': 'system_metrics'}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post('/v1/call', headers=terreno_h, json={'method': 'system_metrics'}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics', 'args': [1]}).status_code,
            422,
        )

        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': ''}):
            res = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data['service']['status'], 'available')
        self.assertEqual(data['service']['engine'], 'sqlite')
        self.assertEqual(data['database']['users'], 3)
        self.assertEqual(data['database']['pending_workers'], 0)
        for commercial_key in ('draft_budgets', 'issued_budgets', 'projects'):
            self.assertNotIn(commercial_key, data['database'])
        self.assertEqual(data['sessions']['active_sessions'], 3)
        self.assertEqual(data['backup']['status'], 'unavailable')
        self.assertEqual(data['host_resources']['status'], 'unavailable')

        with closing(sqlite3.connect(self.state_path)) as state, state:
            state.execute(
                "UPDATE sessions SET absolute_expires=? WHERE account='mayor'",
                (self.now[0],),
            )
        metrics = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
        sessions = self.client.post('/v1/call', headers=admin_h, json={'method': 'active_sessions'})
        self.assertEqual(metrics.status_code, 200, metrics.text)
        self.assertEqual(sessions.status_code, 200, sessions.text)
        self.assertEqual(metrics.json()['sessions']['active_sessions'], 2)
        self.assertEqual({row['account'] for row in sessions.json()}, {'admin', 'terreno'})

    def test_native_dump_appears_only_after_complete_marker(self):
        from backup_monitoring import backup_metric
        bdir = Path(self.tmp.name) / 'native-backups'
        bdir.mkdir()
        path = bdir / 'SEFEL-native-20261214.sql'
        path.write_bytes(b'/* sandbox */\n-- MariaDB dump 10.19\nsynthetic data')
        self.assertEqual(backup_metric(str(bdir))['status'], 'unavailable')
        marker = path.with_suffix('.sha256')
        marker.write_text('x' * 64, encoding='ascii')
        self.assertEqual(backup_metric(str(bdir))['status'], 'unavailable')
        marker.write_text(hashlib.sha256(path.read_bytes()).hexdigest(), encoding='ascii')
        metric = backup_metric(str(bdir))
        self.assertEqual(metric['status'], 'available')
        self.assertEqual(metric['latest_file'], path.name)
        self.assertTrue(metric['sha256_present'])
        later = bdir / 'SEFEL-native-partial.sql'
        later.write_bytes(b'-- MariaDB dump 10.19\npartial')
        os.utime(later, (path.stat().st_mtime + 5, path.stat().st_mtime + 5))
        self.assertEqual(backup_metric(str(bdir))['latest_file'], path.name)
        path.write_bytes(b'not a database dump')
        marker.write_text('a' * 64, encoding='ascii')
        self.assertEqual(backup_metric(str(bdir))['status'], 'unavailable')

    def test_reparse_attribute_is_not_accepted_as_regular_file(self):
        import stat
        from types import SimpleNamespace
        from backup_monitoring import is_regular_file
        regular = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0)
        redirected = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))
        self.assertTrue(is_regular_file(regular))
        self.assertFalse(is_regular_file(redirected))

    def test_native_dump_reparse_points_are_not_followed(self):
        from backup_monitoring import backup_metric
        bdir = Path(self.tmp.name) / 'links'
        bdir.mkdir()
        outside = Path(self.tmp.name) / 'outside.sql'
        outside.write_bytes(b'-- MariaDB dump 10.19\nsynthetic')
        marker_target = Path(self.tmp.name) / 'outside.sha256'
        marker_target.write_text('a' * 64, encoding='ascii')
        candidate = bdir / 'SEFEL-native-link.sql'
        try:
            os.symlink(outside, candidate)
        except OSError as exc:
            self.skipTest('No se permite crear enlaces simbólicos: ' + str(exc))
        candidate.with_suffix('.sha256').write_text('a' * 64, encoding='ascii')
        self.assertEqual(backup_metric(str(bdir))['status'], 'unavailable')
        candidate.unlink()
        candidate.write_bytes(b'-- MariaDB dump 10.19\nsynthetic')
        candidate.with_suffix('.sha256').unlink()
        os.symlink(marker_target, candidate.with_suffix('.sha256'))
        self.assertEqual(backup_metric(str(bdir))['status'], 'unavailable')

    def test_native_metric_does_not_claim_digest_validation(self):
        from backup_monitoring import backup_metric
        bdir = Path(self.tmp.name) / 'native-marker-only'
        bdir.mkdir()
        dump = bdir / 'SEFEL-native-synthetic.sql'
        dump.write_bytes(b'-- MariaDB dump 10.19\nsynthetic content')
        dump.with_suffix('.sha256').write_text('0' * 64, encoding='ascii')
        metric = backup_metric(str(bdir))
        self.assertEqual(metric['status'], 'available')
        self.assertTrue(metric['sha256_present'])
        self.assertNotIn('sha256_verified', metric)

    def test_native_dump_metric_is_restricted_to_administration(self):
        bdir = Path(self.tmp.name) / 'native-api'
        bdir.mkdir()
        dump = bdir / 'SEFEL-native-synthetic.sql'
        dump.write_bytes(b'-- MariaDB dump 10.19\nsynthetic content')
        dump.with_suffix('.sha256').write_text(hashlib.sha256(dump.read_bytes()).hexdigest(), encoding='ascii')
        admin = self.login('admin', 'clave-ficticia-admin-2026')
        mayor = self.login('mayor', 'clave-ficticia-mayor-2026')
        terreno = self.login('terreno', 'clave-ficticia-terreno-26')
        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': str(bdir)}):
            for headers in (mayor, terreno):
                response = self.client.post('/v1/call', headers=headers, json={'method': 'system_metrics'})
                self.assertEqual(response.status_code, 403)
                self.assertNotIn(dump.name, response.text)
            response = self.client.post('/v1/call', headers=admin, json={'method': 'system_metrics'})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['backup']['latest_file'], dump.name)

    def test_metrics_select_latest_completed_backup_and_report_absence(self):
        admin_h = self.login('admin', 'clave-ficticia-admin-2026')
        bdir = Path(self.tmp.name) / 'backups'
        bdir.mkdir()

        def snapshot(name, stamp, marker=None):
            path = bdir / f'SEFEL-{name}.sqlite3'
            with closing(Store(path)):
                pass
            os.utime(path, (stamp, stamp))
            if marker is not None:
                signature = path.with_suffix('.sha256')
                content = hashlib.sha256(path.read_bytes()).hexdigest() if marker != 'broken' else 'abc'
                signature.write_text(content, encoding='ascii')
                mark_time = stamp - 1 if marker == 'stale' else stamp
                os.utime(signature, (mark_time, mark_time))
            return path

        complete = snapshot('completed', 1000, 'valid')
        snapshot('partial', 1001)
        snapshot('invalid-marker', 1002, 'broken')
        snapshot('changed-after-marker', 1003, 'stale')
        (bdir / 'SEFEL-directory.sqlite3').mkdir()

        def metrics():
            response = self.client.post('/v1/call', headers=admin_h, json={'method': 'system_metrics'})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()['backup']

        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': str(bdir)}):
            self.assertEqual(metrics(), {'status': 'available', 'latest_file': complete.name,
                                         'size_bytes': complete.stat().st_size, 'sha256_present': True,
                                         'modified_epoch': 1000})
            complete.unlink()
            unavailable = metrics()
            self.assertEqual(unavailable['status'], 'unavailable')
            self.assertIn('reason', unavailable)

        with patch.dict(os.environ, {'SEFEL_BACKUP_DIR': str(bdir / 'missing')}):
            self.assertEqual(metrics()['status'], 'unavailable')


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MariaMonitoringApiTests(unittest.TestCase):
    def test_system_metrics_on_mariadb(self):
        import pymysql
        from maria_store import MariaStore
        from migrate_to_maria import migrate
        from server_backup import backup

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config.get('host'), '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(6)
        config['database'] = 'sefel_test_mon_' + token
        admin = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                password=config['password'], autocommit=True)
        try:
            with admin.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + config['database'] + '`')
        finally:
            admin.close()

        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'mon', token)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / 'source.sqlite3'
            state_path = root / 'state.sqlite3'
            store = Store(db_path)
            try:
                with patch('core.ITERATIONS', 1000):
                    store.create_admin('admin', 'clave-ficticia-admin-2026')
                    with store.db:
                        store.db.execute("UPDATE users SET role='Administrador' WHERE name='admin'")
            finally:
                store.close()
            migrate(db_path, config, root / 'migration.json')
            backups = root / 'backups'
            scheduled = backup(config, backups)
            partial = backups / 'SEFEL-partial.sqlite3'
            partial.touch()
            later = scheduled.stat().st_mtime + 5
            os.utime(partial, (later, later))
            app = create_app(db_path, state_path, store_factory=lambda: MariaStore(config, root / 'cache'),
                             trusted_hosts=('testserver',))
            with TestClient(app) as client, patch.dict(os.environ, {'SEFEL_BACKUP_DIR': str(backups)}):
                token = client.post('/v1/login', json={'name': 'admin', 'password': 'clave-ficticia-admin-2026'}).json()['token']
                res = client.post('/v1/call', headers={'Authorization': 'Bearer ' + token},
                                  json={'method': 'system_metrics'})
                self.assertEqual(res.status_code, 200, res.text)
                data = res.json()
                self.assertEqual(data['service']['engine'], 'mariadb')
                self.assertEqual(data['database']['users'], 1)
                self.assertNotIn('projects', data['database'])
                self.assertEqual(data['backup']['latest_file'], scheduled.name)
                self.assertTrue(data['backup']['sha256_present'])
                native = backups / 'SEFEL-native-synthetic.sql'
                native.write_bytes(b'-- MariaDB dump 10.19\nsynthetic SQL')
                native.with_suffix('.sha256').write_text(hashlib.sha256(native.read_bytes()).hexdigest(), encoding='ascii')
                native_time = later + 5
                os.utime(native, (native_time, native_time))
                os.utime(native.with_suffix('.sha256'), (native_time, native_time))
                res = client.post('/v1/call', headers={'Authorization': 'Bearer ' + token},
                                  json={'method': 'system_metrics'})
                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(res.json()['backup']['latest_file'], native.name)


if __name__ == '__main__':
    unittest.main()
