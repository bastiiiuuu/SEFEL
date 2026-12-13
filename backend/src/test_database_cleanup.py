"""Limpieza de esquemas creados por pruebas, únicamente en MariaDB local."""
import re
from contextlib import closing

import pymysql


def drop_created_database(config, prefix, token):
    """Elimina solo el nombre exacto asignado por la prueba que lo creó."""
    if (config.get('host') != '127.0.0.1'
            or prefix not in {'log', 'suppliers', 'backup', 'concurrency', 'revisions',
                              'financial_key', 'catalog', 'expense_review', 'receipt'}
            or not re.fullmatch(r'[0-9a-f]{16}', token)
            or config.get('database') != f'sefel_test_{prefix}_{token}'):
        raise ValueError('Se requiere un esquema de prueba local creado por esta ejecución.')
    with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                 password=config['password'], autocommit=True)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS `{config['database']}`")


import unittest
from unittest.mock import patch

class CleanupGuardTests(unittest.TestCase):
    def test_refuses_nonlocal_or_unexpected_database_without_connecting(self):
        config = {'host': '127.0.0.1', 'port': 3306, 'user': 'x', 'password': 'x',
                  'database': 'sefel_test_log_' + 'a' * 16}
        with patch('pymysql.connect') as connect:
            for changed, prefix, token in [
                ({**config, 'host': '192.0.2.1'}, 'log', 'a' * 16),
                ({**config, 'database': 'sefel_main'}, 'log', 'a' * 16),
                (config, 'log', 'b' * 16),
                (config, 'other', 'a' * 16),
            ]:
                with self.subTest(config=changed, prefix=prefix), self.assertRaises(ValueError):
                    drop_created_database(changed, prefix, token)
            connect.assert_not_called()
