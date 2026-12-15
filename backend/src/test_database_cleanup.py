"""Limpieza de esquemas creados por pruebas, únicamente en MariaDB local."""
import hashlib
import re
import unittest
from contextlib import closing
from unittest.mock import patch

import pymysql


def drop_created_database(config, prefix, token):
    """Elimina solo el nombre exacto asignado por la prueba que lo creó."""
    lengths = {'log': 16, 'suppliers': 16, 'backup': 16, 'concurrency': 16,
               'revisions': 16, 'financial_key': 16, 'catalog': 16,
               'expense_review': 16, 'receipt': 16, 'definer': 16,
               'workers': 12, 'mon': 12, 'perf': 12,
               'password_reset': 12, 'issued_restore': 12, 'ref': 12,
               'validity': 16, 'import': 16, 'unit_price': 16,
               'price_old': 14, 'price_restore': 14,
               'session_restore': 12, 'artifact': 12, 'v5': 16, 'provision': 16}
    if (config.get('host') != '127.0.0.1'
            or prefix not in lengths
            or not re.fullmatch(r'[0-9a-f]{%d}' % lengths[prefix], token)
            or config.get('database') != f'sefel_test_{prefix}_{token}'):
        raise ValueError('Se requiere un esquema de prueba local creado por esta ejecución.')
    with closing(pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                 password=config['password'], autocommit=True)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS `{config['database']}`")
            if prefix == 'provision':
                worker = 'sefel_app_' + hashlib.sha256(config['database'].encode()).hexdigest()[:10]
                for host in ('127.0.0.1', 'localhost'):
                    cursor.execute('DROP USER IF EXISTS %s@%s', (worker, host))


def provision_test_database(case, source, config, token, runtime_path, report_path):
    """Register cleanup only after this test has created its destination."""
    from migrate_to_maria import import_snapshot
    from provision_maria import provision

    if config.get('host') != '127.0.0.1' or not re.fullmatch(r'[0-9a-f]{16}', token):
        raise ValueError('Se requiere un esquema de provisión de prueba local.')
    database = f'sefel_test_provision_{token}'

    def tracked_import(source, destination, report, *, target, create_destination):
        def create_and_register():
            create_destination()
            case.addCleanup(drop_created_database, destination.copy(), 'provision', token)

        return import_snapshot(source, destination, report, target=target, create_destination=create_and_register)

    with patch('provision_maria.import_snapshot', side_effect=tracked_import):
        return provision(source, config, database, runtime_path, report_path)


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
