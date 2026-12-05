"""Provision a NEW SEFEL database and restricted runtime identity, offline only."""
import argparse
import hashlib
import json
import re
import secrets
from contextlib import ExitStack
from pathlib import Path
from expense_review_integrity import ExpenseReviewSnapshotError
from financial_idempotency import FinancialConfirmationError
from issued_snapshot_validation import IssuedSnapshotError
from migrate_to_maria import RestoreInProgress, RestorePacketLimitError, import_snapshot, locked_restore_destination, reserve_output
from maria_store import MariaStore
from project_log_integrity import ProjectLogSnapshotError
from snapshot_checksum import SnapshotChecksumError
from supplier_price_integrity import SupplierPriceSnapshotError


def provision(source,admin_config,database,runtime_path,report_path):
    if not re.fullmatch(r'sefel_[a-z0-9_]{1,35}',database):raise ValueError('Nombre de base inválido.')
    runtime_path=Path(runtime_path)
    if runtime_path.exists():raise ValueError('Ya existe una configuración; no se reemplazan credenciales.')
    if admin_config.get('host','127.0.0.1') not in ('127.0.0.1','localhost'):raise ValueError('Ejecuta la provisión dentro del servidor.')
    user='sefel_app_'+hashlib.sha256(database.encode()).hexdigest()[:10]
    password=secrets.token_urlsafe(36)
    runtime_path.parent.mkdir(parents=True,exist_ok=True)
    with ExitStack() as resources:
        runtime_file = resources.enter_context(reserve_output(runtime_path))
        report_file = resources.enter_context(reserve_output(report_path))
        config = {**admin_config, 'database': database}
        connection = resources.enter_context(locked_restore_destination(config))
        with connection.raw.cursor() as cursor:
            cursor.execute('SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s',(database,))
            if cursor.fetchone():raise ValueError('La base ya existe. No se modificó.')
            cursor.execute('SELECT 1 FROM mysql.user WHERE User=%s',(user,))
            if cursor.fetchone():raise ValueError('La identidad ya existe. No se modificó.')

        def create_destination():
            with connection.raw.cursor() as cursor:
                cursor.execute(f'CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')

        import_snapshot(source, config, report_file, target=connection, create_destination=create_destination)
        with connection.raw.cursor() as cursor:
            for host in ('127.0.0.1','localhost'):
                cursor.execute('CREATE USER %s@%s IDENTIFIED BY %s',(user,host,password))
                cursor.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON `'+database+'`.* TO %s@%s',(user,host))
        runtime={**{k:v for k,v in admin_config.items() if k in ('host','port')},'database':database,'user':user,'password':password}
        check=MariaStore(runtime,runtime_path.parent/'cache')
        try:check.db.execute('SELECT COUNT(*) AS count FROM budgets').fetchone()
        finally:check.close()
        json.dump(runtime, runtime_file, indent=2)
        return database


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--admin-config',type=Path,required=True);parser.add_argument('--database',default='sefel_main')
    parser.add_argument('--runtime-config',type=Path,required=True);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    try:provision(args.source,json.loads(args.admin_config.read_text(encoding='utf-8-sig')),args.database,args.runtime_config,args.report)
    except (ExpenseReviewSnapshotError, FinancialConfirmationError, IssuedSnapshotError, RestoreInProgress,
            RestorePacketLimitError, SnapshotChecksumError, ProjectLogSnapshotError, SupplierPriceSnapshotError) as error:raise SystemExit(str(error)) from None
    except Exception:raise SystemExit('Provisión no completada. Conserva el origen y revisa el destino aislado. No se modificó FiveM.') from None
    print('Base SEFEL importada y configuración privada creada. No se publicaron puertos ni se activó el servicio.')


if __name__=='__main__':main()
