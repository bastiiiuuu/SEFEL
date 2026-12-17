"""Check restored MariaDB protection triggers and the dedicated definer without changing the database."""
import argparse
import json
import re
import sys
from contextlib import closing
from pathlib import Path

import pymysql

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from maria_store import Connection, protection_triggers


def action_signature(action):
    sql = ' '.join(action.split())
    # Clean installs wrap unconditional signals in IF TRUE; migration 006 uses a bare signal.
    unconditional = re.fullmatch(r"BEGIN IF TRUE THEN (SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='[^']+'); END IF; END", sql)
    return unconditional.group(1) if unconditional else sql


def check_restore(config, definer_user, definer_host, *, require_empty_worker_resets=False):
    if config.get('host') != '127.0.0.1' or not re.fullmatch(r'sefel_test_[a-z0-9_]+', config['database']):
        raise ValueError('Usa un esquema sefel_test_* de una instancia aislada en 127.0.0.1.')

    expected = {}
    for definition in protection_triggers():
        header, _, action = definition.partition(' FOR EACH ROW ')
        _, _, name, timing, event, _, table = header.split()
        expected[name] = (table, timing, event, action_signature(action))

    with closing(Connection(config)) as db:
        version = db.execute('SELECT schema_version FROM sefel_metadata').fetchone()
        if version != {'schema_version': 6}:
            raise ValueError('El esquema restaurado no es SEFEL 6.')
        rows = db.execute('''
            SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING,
                   EVENT_MANIPULATION, ACTION_STATEMENT, DEFINER
            FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()
        ''').fetchall()
        account = db.execute("""
            SELECT JSON_CONTAINS(Priv, 'true', '$.account_locked') AS locked
            FROM mysql.global_priv WHERE User=? AND Host=?
        """, (definer_user, definer_host)).fetchone()
        grants = db.execute('''
            SELECT TABLE_NAME, PRIVILEGE_TYPE FROM information_schema.TABLE_PRIVILEGES
            WHERE TABLE_SCHEMA=DATABASE() AND GRANTEE=CONCAT(QUOTE(?), '@', QUOTE(?))
        ''', (definer_user, definer_host)).fetchall()

        reset_check = {}
        if require_empty_worker_resets:
            installed = db.execute(
                "SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() "
                "AND TABLE_NAME='worker_password_resets' AND TABLE_TYPE='BASE TABLE'"
            ).fetchone()
            if installed:
                pending = db.execute('SELECT EXISTS(SELECT 1 FROM worker_password_resets) AS present').fetchone()
                reset_check['worker_password_resets'] = 'populated' if pending['present'] else 'empty'
            else:
                reset_check['worker_password_resets'] = 'missing'

    by_name = {row['TRIGGER_NAME']: row for row in rows}
    required = {(table, permission) for table, *_ in expected.values() for permission in ('SELECT', 'TRIGGER')}
    actual = {(row['TABLE_NAME'], row['PRIVILEGE_TYPE']) for row in grants}
    issues = {
        'missing_triggers': sorted(expected.keys() - by_name.keys()),
        'unreadable_triggers': [],
        'altered_triggers': [],
        'unexpected_definer_triggers': [],
        'missing_direct_grants': [f'{table}.{grant}' for table, grant in sorted(required - actual)],
    }
    for name in sorted(expected.keys() & by_name.keys()):
        row = by_name[name]
        if row['ACTION_STATEMENT'] is None or row['DEFINER'] is None:
            issues['unreadable_triggers'].append(name)
            continue
        metadata = (row['EVENT_OBJECT_TABLE'], row['ACTION_TIMING'], row['EVENT_MANIPULATION'],
                    action_signature(row['ACTION_STATEMENT']))
        if metadata != expected[name]:
            issues['altered_triggers'].append(name)
        if row['DEFINER'] != f'{definer_user}@{definer_host}':
            issues['unexpected_definer_triggers'].append(name)

    account_exists = account is not None
    account_locked = account_exists and account['locked'] == 1
    return {'passed': account_locked and not any(issues.values())
                      and reset_check.get('worker_password_resets', 'empty') == 'empty',
            'expected_triggers': len(expected), 'observed_expected_triggers': len(expected.keys() & by_name.keys()),
            'definer_exists': account_exists, 'definer_locked': account_locked, **issues, **reset_check}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maria-config', type=Path, required=True)
    parser.add_argument('--definer-user', required=True)
    parser.add_argument('--definer-host', required=True)
    parser.add_argument('--require-empty-worker-resets', action='store_true',
                        help='Exige la tabla de 013 sin códigos temporales restaurados.')
    args = parser.parse_args()
    try:
        config = json.loads(args.maria_config.read_text(encoding='utf-8-sig'))
        result = check_restore(config, args.definer_user, args.definer_host,
                               require_empty_worker_resets=args.require_empty_worker_resets)
    except (OSError, TypeError, ValueError, KeyError, pymysql.MySQLError):
        print('No se pudo verificar. Revisa la configuración privada, el esquema de ensayo y los permisos de diagnóstico.',
              file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
