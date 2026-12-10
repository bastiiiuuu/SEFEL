"""Comprueba el empaquetado portable sin utilizar binarios comerciales."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile


@unittest.skipUnless(os.name == 'nt', 'El empaquetado requiere PowerShell en Windows')
class PortablePackageTests(unittest.TestCase):
    def test_portable_preserves_inputs_and_refuses_overwrite(self):
        script = Path(__file__).resolve().parents[1] / 'desktop' / 'tools' / 'package-portable.ps1'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build = root / 'build'
            build.mkdir()
            contents = {'sefel.exe': b'ejecutable sintetico', 'WebView2Loader.dll': b'cargador sintetico'}
            for name, data in contents.items():
                (build / name).write_bytes(data)
            archive = root / 'portable.zip'
            command = ['powershell.exe', '-NoProfile', '-File', str(script), '-BuildDirectory', str(build), '-Destination', str(archive)]
            env = {**os.environ, 'PSModulePath': str(Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')}
            result = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=30, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            original_hash = hashlib.sha256(archive.read_bytes()).digest()
            with zipfile.ZipFile(archive) as zipped:
                self.assertEqual(set(zipped.namelist()), set(contents))
                for name, data in contents.items():
                    self.assertEqual(zipped.read(name), data)
            retry = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=30, env=env)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(hashlib.sha256(archive.read_bytes()).digest(), original_hash)

    def test_missing_loader_does_not_publish_a_zip(self):
        script = Path(__file__).resolve().parents[1] / 'desktop' / 'tools' / 'package-portable.ps1'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'sefel.exe').write_bytes(b'ejecutable sintetico')
            archive = root / 'portable.zip'
            result = subprocess.run(
                ['powershell.exe', '-NoProfile', '-File', str(script), '-BuildDirectory', str(root), '-Destination', str(archive)],
                capture_output=True, text=True, errors='replace', timeout=30,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(archive.exists())


if __name__ == '__main__':
    unittest.main()
