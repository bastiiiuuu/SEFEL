import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'src'))
suite = unittest.defaultTestLoader.discover(str(root/'src'), pattern='test_*.py')
gui_methods = {'test_cancel_local_mode_does_not_open_database', 'test_draft_form_allows_no_clients',
               'test_local_business_download_excludes_accounts'}
def backend_only(items):
    result = unittest.TestSuite()
    for item in items:
        if isinstance(item, unittest.TestSuite):
            result.addTest(backend_only(item))
        elif item._testMethodName not in gui_methods:
            result.addTest(item)
    return result
print('Selección backend: excluye 3 métodos GUI del módulo mixto test_rc2_review; fuente conservada.')
suite = backend_only(suite)
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
