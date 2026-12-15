"""Windows-only fail-closed checks for the native backup entry point."""
import json
import os
import csv
import ctypes
from ctypes import wintypes
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == 'nt', 'Windows ACLs are required')
class NativeBackupSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.config = self.folder / 'config.json'
        self.secret = 'synthetic-password-never-log'
        self.config.write_text(json.dumps({
            'host': '127.0.0.1', 'port': 13314, 'database': 'sefel_test_fixture',
            'user': 'fixture', 'password': self.secret,
        }), encoding='utf-8')
        self.script = Path(__file__).with_name('backup-native-mariadb.ps1')
        self.client = self.folder / 'fake-client.cmd'
        self.client.write_text('@echo off\necho 1\t0\t5\nexit /b 0\n', encoding='ascii')

    def run_backup(self, expected='sefel_test_fixture', executable=None):
        env = {**os.environ, 'SEFEL_FAKE_RAN': str(self.folder / 'fake-ran'), 'SEFEL_FAKE_WROTE': str(self.folder / 'fake-wrote'), 'SEFEL_FAKE_DIR': str(self.folder), 'PSModulePath': str(Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')}
        return subprocess.run([
            'powershell.exe', '-NoProfile', '-File', str(self.script),
            '-ConfigPath', str(self.config), '-ClientExecutable', str(self.client), '-DumpExecutable', str(executable or Path(os.environ['SystemRoot']) / 'System32' / 'where.exe'),
            '-Destination', str(self.folder), '-ExpectedSchema', expected,
        ], capture_output=True, text=True, errors='replace', timeout=20, env=env)

    def protect_folder(self):
        output = subprocess.check_output(['whoami.exe', '/user', '/fo', 'csv', '/nh'], text=True)
        sid = next(csv.reader([output.strip()]))[1]
        grants = [f'*{value}:(OI)(CI)F' for value in (sid, 'S-1-5-18', 'S-1-5-32-544')]
        result = subprocess.run(['icacls.exe', str(self.folder), '/inheritance:r', '/grant:r', *grants],
                                capture_output=True, text=True, errors='replace', timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        owner = subprocess.run(['icacls.exe', str(self.folder), '/setowner', f'*{sid}', '/T', '/C'],
                               capture_output=True, text=True, errors='replace', timeout=20)
        self.assertEqual(owner.returncode, 0, owner.stderr)

    def assert_refused(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(self.secret, result.stdout + result.stderr)
        self.assertFalse(list(self.folder.glob('*.sql')))
        self.assertFalse(list(self.folder.glob('*.sha256')))
        self.assertFalse(list(self.folder.glob('*.partial')))

    def test_wrong_schema_is_refused_before_dump(self):
        self.protect_folder()
        result = self.run_backup('sefel_test_other')
        self.assert_refused(result)
        self.assertIn('configuraci', result.stderr.lower())

    def test_broad_access_is_refused(self):
        self.protect_folder()
        subprocess.run(['icacls.exe', str(self.folder), '/grant', '*S-1-1-0:(OI)(CI)R'],
                       check=True, capture_output=True, timeout=20)
        result = self.run_backup()
        self.assert_refused(result)
        self.assertIn('identidad no autorizada', result.stderr.lower())

    def test_failed_dump_never_publishes_a_marker(self):
        self.protect_folder()
        fake = self.folder / 'fake-dump.cmd'
        fake.write_text('@echo off\necho ran > "%SEFEL_FAKE_RAN%"\nfor %%F in ("%SEFEL_FAKE_DIR%\\*.sql.partial") do (\n >"%%~F" echo partial\n echo wrote > "%SEFEL_FAKE_WROTE%"\n)\nexit /b 5\n', encoding='ascii')
        result = self.run_backup(executable=fake)
        self.assert_refused(result)
        self.assertIn('volcado mariadb', result.stderr.lower())
        self.assertTrue((self.folder / 'fake-ran').exists())
        self.assertTrue((self.folder / 'fake-wrote').exists())

    def test_empty_dump_with_success_exit_is_not_published(self):
        self.protect_folder()
        fake = self.folder / 'fake-empty-dump.cmd'
        fake.write_text('@echo off\nexit /b 0\n', encoding='ascii')
        result = self.run_backup(executable=fake)
        self.assert_refused(result)
        self.assertIn('volcado mariadb', result.stderr.lower())

    def test_nontransactional_table_is_refused(self):
        self.protect_folder()
        self.client.write_text('@echo off\necho 1\t1\t5\nexit /b 0\n', encoding='ascii')
        result = self.run_backup()
        self.assert_refused(result)
        self.assertIn('innodb', result.stderr.lower())

    def test_missing_backup_privilege_is_refused(self):
        self.protect_folder()
        self.client.write_text('@echo off\necho 1\t0\t4\nexit /b 0\n', encoding='ascii')
        result = self.run_backup()
        self.assert_refused(result)
        self.assertIn('concesiones directas', result.stderr.lower())

    def test_broad_config_access_is_refused(self):
        self.protect_folder()
        subprocess.run(['icacls.exe', str(self.config), '/grant', '*S-1-1-0:R'],
                       check=True, capture_output=True, timeout=20)
        result = self.run_backup()
        self.assert_refused(result)
        self.assertIn('identidad no autorizada', result.stderr.lower())

    def test_invalid_config_does_not_echo_its_contents(self):
        self.protect_folder()
        self.config.write_text('{"password":"' + self.secret, encoding='utf-8')
        result = self.run_backup()
        self.assert_refused(result)
        self.assertIn('configuraci', result.stderr.lower())

    def test_concurrent_backup_is_refused_before_dump(self):
        self.protect_folder()
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.CreateFileW(str(self.folder / '.sefel-native-backup.lock'), 0xC0000000,
                                    0, None, 4, 0x80, None)
        self.assertNotEqual(handle, ctypes.c_void_p(-1).value)
        try:
            result = self.run_backup()
            self.assert_refused(result)
            self.assertIn('respaldo en curso', result.stderr.lower())
        finally:
            kernel.CloseHandle(handle)


if __name__ == '__main__':
    unittest.main()
