"""Checks for the scheduling preflight; no production services are used."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == 'nt', 'Requires Windows PowerShell')
class ScheduledNativeBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copy2(Path(__file__).with_name('backup-native-scheduled.ps1'), self.root)
        (self.root / 'backup-native-mariadb.ps1').write_text(
            "param($ConfigPath,$Destination,$ClientExecutable,$DumpExecutable,$ExpectedSchema)\n"
            "Set-Content -LiteralPath (Join-Path $Destination 'marker') -Value ran\n"
            "[pscustomobject]@{Schema=$ExpectedSchema;Bytes=1;SHA256=('a'*64)}\n", encoding='utf-8')
        self.config = self.root / 'config.json'
        self.settings = {'host': '127.0.0.1', 'port': 3307, 'database': 'sefel_test_fixture',
                         'user': 'fixture', 'password': 'synthetic-password-never-log'}
        self.client = self.root / 'client.cmd'
        self.client.write_text('@echo 100\n', encoding='ascii')
        output = subprocess.check_output(['whoami.exe', '/user', '/fo', 'csv', '/nh'], text=True)
        sid = next(csv.reader([output.strip()]))[1]
        self.sid = sid
        grants = [f'*{value}:(OI)(CI)F' for value in (sid, 'S-1-5-18', 'S-1-5-32-544')]
        subprocess.run(['icacls.exe', str(self.root), '/inheritance:r', '/grant:r', *grants],
                       check=True, capture_output=True, timeout=20)
        subprocess.run(['icacls.exe', str(self.root), '/setowner', f'*{sid}', '/T', '/C'],
                       check=True, capture_output=True, timeout=20)

    def run_backup(self, limit=0, dump=None, expected="sefel_test_fixture"):
        self.config.write_text(json.dumps(self.settings), encoding='utf-8')
        subprocess.run(['icacls.exe', str(self.config), '/setowner', f'*{self.sid}'],
                       check=True, capture_output=True, timeout=20)
        return subprocess.run(['powershell.exe', '-NoProfile', '-File', str(self.root / 'backup-native-scheduled.ps1'),
                               '-ConfigPath', str(self.config), '-Destination', str(self.root),
                               '-ClientExecutable', str(self.client), '-DumpExecutable', str(dump or self.client),
                               '-ExpectedSchema', expected, '-MinimumFreeBytes', str(limit)],
                              capture_output=True, text=True, timeout=20,
                              env={**os.environ, 'PSModulePath': str(Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')})

    def test_success_records_hash_without_password(self):
        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.root / 'marker').exists())
        self.assertIn(' OK ', (self.root / 'backup-events.log').read_text(encoding='utf-8-sig'))
        self.assertNotIn(self.settings['password'], result.stdout + result.stderr +
                         (self.root / 'backup-events.log').read_text(encoding='utf-8-sig'))

    def test_insufficient_space_prevents_dump(self):
        self.assertNotEqual(self.run_backup(9223372036854775807).returncode, 0)
        self.assertFalse((self.root / 'marker').exists())

    def test_schema_mismatch_prevents_dump(self):
        self.settings['database'] = 'different_schema'
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertFalse((self.root / 'marker').exists())

    def test_client_error_prevents_dump(self):
        self.client.write_text('@exit /b 1\n', encoding='ascii')
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertFalse((self.root / 'marker').exists())

    def test_negative_space_margin_prevents_dump(self):
        self.assertNotEqual(self.run_backup(-1).returncode, 0)
        self.assertFalse((self.root / 'marker').exists())

    def test_insecure_config_refused_before_client_reads_password(self):
        self.config.write_text(json.dumps(self.settings), encoding='utf-8')
        subprocess.run(['icacls.exe', str(self.config), '/grant', '*S-1-1-0:R'],
                       check=True, capture_output=True, timeout=20)
        self.client.write_text('@echo ran > "%~dp0client-ran"\n@echo 100\n', encoding='ascii')
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertFalse((self.root / 'client-ran').exists())

    def test_wrapper_runs_real_backup_entrypoint_and_verifies_marker(self):
        shutil.copy2(Path(__file__).with_name('backup-native-mariadb.ps1'), self.root)
        self.client.write_text(
            '@echo off\nif exist "%~dp0queried" (echo 1 0 5) else (type nul > "%~dp0queried" & echo 100)\n',
            encoding='ascii')
        dump = self.root / 'dump.cmd'
        dump.write_text(
            '@echo off\necho %* > "%~dp0dump-args.txt"\n'
            'for %%F in ("%~dp0*.sql.partial") do >"%%~F" echo synthetic-sql\n',
            encoding='ascii')
        result = self.run_backup(dump=dump)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        arguments = (self.root / 'dump-args.txt').read_text(encoding='ascii')
        self.assertIn('--ignore-table-data=sefel_test_fixture.worker_password_resets', arguments)
        sql = list(self.root.glob('*.sql'))
        markers = list(self.root.glob('*.sha256'))
        self.assertEqual((len(sql), len(markers)), (1, 1))
        self.assertEqual(hashlib.sha256(sql[0].read_bytes()).hexdigest(), markers[0].read_text().strip())
        self.assertIn(' OK ', (self.root / 'backup-events.log').read_text(encoding='utf-8-sig'))

    def test_unrelated_schema_is_rejected_before_client_access(self):
        self.settings['database'] = 'unrelated_database'
        self.client.write_text('@echo ran > "%~dp0client-ran"\n@echo 100\n', encoding='ascii')
        self.assertNotEqual(self.run_backup(expected='unrelated_database').returncode, 0)
        self.assertFalse((self.root / 'client-ran').exists())

    def test_insecure_destination_refused_before_client_access(self):
        subprocess.run(['icacls.exe', str(self.root), '/grant', '*S-1-1-0:(OI)(CI)R'],
                       check=True, capture_output=True, timeout=20)
        self.client.write_text('@echo ran > "%~dp0client-ran"\n@echo 100\n', encoding='ascii')
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertFalse((self.root / 'client-ran').exists())
        self.assertFalse((self.root / 'backup-events.log').exists())

    def test_failed_native_backup_never_records_success(self):
        (self.root / 'backup-native-mariadb.ps1').write_text(
            "param($ConfigPath,$Destination,$ClientExecutable,$DumpExecutable,$ExpectedSchema)\nthrow 'synthetic failure'\n",
            encoding='utf-8')
        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0)
        log = (self.root / 'backup-events.log').read_text(encoding='utf-8-sig')
        self.assertIn(' ERROR', log)
        self.assertNotIn(' OK ', log)
        self.assertNotIn(self.settings['password'], result.stdout + result.stderr + log)

    def test_first_run_never_creates_a_public_log(self):
        # A protected parent may still contain a permissive CREATOR OWNER ACE.
        subprocess.run(['icacls.exe', str(self.root), '/grant', '*S-1-3-0:(OI)(CI)(IO)F'],
                       check=True, capture_output=True, timeout=20)
        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.root / 'marker').exists())
        self.assertFalse((self.root / 'backup-events.log').exists())

    def test_reparse_point_log_is_refused_without_touching_target(self):
        target = self.root / 'target.txt'
        target.write_text('unchanged', encoding='utf-8')
        try:
            os.symlink(target, self.root / 'backup-events.log')
        except OSError as exc:
            self.skipTest('Windows does not permit symlink creation: ' + str(exc))
        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(target.read_text(encoding='utf-8'), 'unchanged')
        self.assertFalse((self.root / 'marker').exists())

    def test_junction_destination_is_refused_before_client_access(self):
        target = self.root / 'target-dir'
        target.mkdir()
        junction = self.root / 'junction'
        created = subprocess.run(['cmd.exe', '/c', 'mklink', '/J', str(junction), str(target)],
                                 capture_output=True, text=True, timeout=20)
        if created.returncode:
            self.skipTest('Windows did not permit junction creation')
        self.addCleanup(lambda: subprocess.run(['cmd.exe', '/c', 'rmdir', str(junction)],
                                               capture_output=True, timeout=20))
        self.config.write_text(json.dumps(self.settings), encoding='utf-8')
        subprocess.run(['icacls.exe', str(self.config), '/setowner', f'*{self.sid}'],
                       check=True, capture_output=True, timeout=20)
        result = subprocess.run(['powershell.exe', '-NoProfile', '-File',
                                 str(self.root / 'backup-native-scheduled.ps1'),
                                 '-ConfigPath', str(self.config), '-Destination', str(junction),
                                 '-ClientExecutable', str(self.client), '-DumpExecutable', str(self.client),
                                 '-ExpectedSchema', 'sefel_test_fixture', '-MinimumFreeBytes', '0'],
                                capture_output=True, text=True, timeout=20,
                                env={**os.environ, 'PSModulePath': str(Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')})
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((target / 'backup-events.log').exists())
        self.assertFalse((target / 'marker').exists())

    def test_hardlinked_log_is_rejected_without_changing_target(self):
        target = self.root / 'target-hardlink.txt'
        target.write_text('unchanged', encoding='utf-8')
        os.link(target, self.root / 'backup-events.log')
        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(target.read_text(encoding='utf-8'), 'unchanged')
        self.assertFalse((self.root / 'marker').exists())

    def test_existing_valid_log_allows_subsequent_backups(self):
        self.assertEqual(self.run_backup().returncode, 0)
        self.assertEqual(self.run_backup().returncode, 0)
        entries = (self.root / 'backup-events.log').read_text(encoding='utf-8-sig').splitlines()
        self.assertEqual(len(entries), 2)
        self.assertTrue(all(' OK ' in entry for entry in entries))

    def test_untrusted_path_cannot_replace_hardlink_inspection(self):
        log = self.root / 'backup-events.log'
        log.write_text('prior\n', encoding='utf-8')
        subprocess.run(['icacls.exe', str(log), '/setowner', f'*{self.sid}'],
                       check=True, capture_output=True, timeout=20)
        fake = self.root / 'fsutil.cmd'
        fake.write_text('@echo hijacked > "%~dp0hijacked"\n@echo only-one\n', encoding='ascii')
        env = {**os.environ, 'PATH': str(self.root) + os.pathsep + os.environ.get('PATH', ''),
               'PSModulePath': str(Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')}
        self.config.write_text(json.dumps(self.settings), encoding='utf-8')
        subprocess.run(['icacls.exe', str(self.config), '/setowner', f'*{self.sid}'],
                       check=True, capture_output=True, timeout=20)
        result = subprocess.run(['powershell.exe', '-NoProfile', '-File',
                                 str(self.root / 'backup-native-scheduled.ps1'),
                                 '-ConfigPath', str(self.config), '-Destination', str(self.root),
                                 '-ClientExecutable', str(self.client), '-DumpExecutable', str(self.client),
                                 '-ExpectedSchema', 'sefel_test_fixture', '-MinimumFreeBytes', '0'],
                                capture_output=True, text=True, timeout=20, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.root / 'hijacked').exists())
