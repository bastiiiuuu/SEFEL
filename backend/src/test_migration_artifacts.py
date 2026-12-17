import hashlib
import io
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

import pymysql
from PIL import Image

from core import Store
from maria_store import Connection, MariaStore
from migrate_to_maria import import_snapshot, migrate
from provision_maria import provision
from test_database_cleanup import drop_created_database, provision_test_database


class LegacyMigrationBackupTests(unittest.TestCase):
    def test_import_keeps_an_unmodified_copy_of_the_legacy_schema(self):
        class StopAtDestinationDDL(Exception):
            pass

        for provisioning in (False, True):
            with self.subTest(provisioning=provisioning), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / 'antiguo.sqlite3'
                with closing(Store(source)) as store, store.db:
                    store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa original')")
                with closing(sqlite3.connect(source)) as db:
                    db.executescript("""
                        DROP TABLE project_budget_links;
                        DROP TABLE projects;
                        CREATE TABLE projects(
                            id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
                            state TEXT NOT NULL CHECK(state IN ('Enviado a cliente','Proyecto Aprobado',
                                'Proyecto en Ejecución','Proyecto Finalizado')), updated_at TEXT NOT NULL);
                    """)
                    expected = list(db.iterdump())
                original_bytes = source.read_bytes()

                target = Mock()

                def execute(statement):
                    if statement == 'SHOW TABLES':
                        return Mock(fetchall=Mock(return_value=[]))
                    raise StopAtDestinationDDL

                target.execute.side_effect = execute
                create_destination = Mock() if provisioning else None
                with patch('migrate_to_maria._check_pdf_packet_sizes'), self.assertRaises(StopAtDestinationDDL):
                    import_snapshot(source, {'database': 'sefel_test_legacy_backup'}, io.StringIO(),
                                    target=target, create_destination=create_destination)

                backup, = root.glob('antiguo-antes-mariadb-*.sqlite3')
                with closing(sqlite3.connect(backup.as_uri() + '?mode=ro', uri=True)) as copy:
                    self.assertEqual(list(copy.iterdump()), expected)
                self.assertEqual(source.read_bytes(), original_bytes)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'MariaDB aislada no configurada')
class MigrationArtifactTests(unittest.TestCase):
    def test_restore_rejects_a_second_import_to_the_same_destination_before_copying(self):
        from migrate_to_maria import backup_source

        for provisioning in (False, True):
            with self.subTest(provisioning=provisioning), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                if provisioning:
                    token = secrets.token_hex(8)
                    config = dict(self.config, database=f'sefel_test_provision_{token}')
                else:
                    config = self.empty_database()
                first, second = root / 'primero.sqlite3', root / 'segundo.sqlite3'
                for source, name in ((first, 'Primera empresa'), (second, 'Segunda empresa')):
                    with closing(Store(source)) as store, store.db:
                        store.db.execute('INSERT INTO company(id,name) VALUES(1,?)', (name,))
                waiting, resume = Event(), Event()

                def hold_first(source, path):
                    if path == first:
                        waiting.set()
                        if not resume.wait(30):
                            raise RuntimeError('La prueba no reanudó la primera importación.')
                    return backup_source(source, path)

                report = root / 'primero.json'
                with patch('migrate_to_maria.backup_source', side_effect=hold_first), ThreadPoolExecutor() as pool:
                    if provisioning:
                        winner = pool.submit(provision_test_database, self, first, config, token,
                                             root / 'runtime.json', report)
                    else:
                        winner = pool.submit(migrate, first, config, report)
                    try:
                        self.assertTrue(waiting.wait(15), 'La primera importación no llegó a leer el destino.')
                        with self.assertRaisesRegex(ValueError, 'otra restauración o provisión'):
                            migrate(second, config, root / 'segundo.json')
                        with self.assertRaisesRegex(ValueError, 'otra restauración o provisión'):
                            provision(second, config, config['database'], root / 'otro-runtime.json',
                                      root / 'otra-provision.json')
                    finally:
                        resume.set()
                    winner.result(timeout=40)

                self.assertFalse((root / 'segundo.json').exists())
                self.assertFalse((root / 'otro-runtime.json').exists())
                self.assertFalse((root / 'otra-provision.json').exists())
                self.assertEqual(list(root.glob('segundo-antes-mariadb-*.sqlite3')), [])
                self.assertEqual(json.loads(report.read_text(encoding='utf-8'))['tables']['company']['count'], 1)
                with closing(Connection(config)) as db:
                    self.assertEqual(db.execute('SELECT name FROM company').fetchone()['name'], 'Primera empresa')
                with self.assertRaisesRegex(ValueError, 'destino debe estar vacía'):
                    migrate(second, config, root / 'reintento.json')

    def setUp(self):
        self.config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(self.config['host'], '127.0.0.1')
        self.assertTrue(self.config['database'].startswith('sefel_test_'))
        self.config['database'] = 'sefel_test_artifact_' + secrets.token_hex(6)

    def test_restore_rejects_an_invalid_or_mismatched_published_checksum(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'respaldo.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa original')")
            original = source.read_bytes()
            marker = source.with_suffix('.sha256')
            published = hashlib.sha256(original).hexdigest()
            with closing(sqlite3.connect(source)) as db, db:
                db.execute("UPDATE company SET name='Empresa modificada' WHERE id=1")
            modified = source.read_bytes()
            report = root / 'informe.json'
            runtime = root / 'entorno.json'
            token = secrets.token_hex(8)
            fresh = f'sefel_test_provision_{token}'
            for checksum in (published, 'marcador incompleto'):
                with self.subTest(checksum=checksum):
                    marker.write_text(checksum, encoding='ascii')
                    with self.assertRaisesRegex(ValueError, 'SHA-256'):
                        migrate(source, config, report)
                    with self.assertRaisesRegex(ValueError, 'SHA-256'):
                        provision(source, config, fresh, runtime, report)
                    self.assertFalse(report.exists())
                    self.assertFalse(runtime.exists())
                    self.assertEqual(source.read_bytes(), modified)
                    self.assertEqual(list(root.glob('*-antes-mariadb-*.sqlite3')), [])
                    self.assertEqual(list(root.glob('.sefel-verify-*')), [])
                    with closing(Connection(config)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())
                    with closing(self.admin()) as admin, admin.cursor() as cursor:
                        cursor.execute('SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (fresh,))
                        self.assertIsNone(cursor.fetchone())

            source.write_bytes(original)
            marker.write_text(published.upper() + '\n', encoding='ascii')
            self.assertEqual(provision_test_database(self, source, config, token, runtime, report), fresh)
            self.assertEqual(list(root.glob('.sefel-verify-*')), [])
            with closing(Connection({**config, 'database': fresh})) as db:
                self.assertEqual(db.execute('SELECT name FROM company').fetchone()['name'], 'Empresa original')

    def test_restore_reads_only_the_sqlite_bytes_covered_by_the_published_checksum(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'respaldo.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa del respaldo')")
            with closing(sqlite3.connect(source)) as writer:
                self.assertEqual(writer.execute('PRAGMA journal_mode=WAL').fetchone()[0], 'wal')
                published = hashlib.sha256(source.read_bytes()).hexdigest()
                source.with_suffix('.sha256').write_text(published, encoding='ascii')
                with writer:
                    writer.execute("UPDATE company SET name='Cambio local en WAL' WHERE id=1")
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), published)
                self.assertEqual(writer.execute('SELECT name FROM company').fetchone()[0], 'Cambio local en WAL')
                migrate(source, config, root / 'informe.json')
                self.assertEqual(writer.execute('SELECT name FROM company').fetchone()[0], 'Cambio local en WAL')
            with closing(Connection(config)) as db:
                self.assertEqual(db.execute('SELECT name FROM company').fetchone()['name'], 'Empresa del respaldo')

    def admin(self):
        return pymysql.connect(host=self.config['host'], port=self.config['port'], user=self.config['user'],
                               password=self.config['password'], autocommit=True)

    def test_provision_rejects_invalid_source_before_reserving_the_database(self):
        for problem in ('missing', 'invalid', 'schema'):
            with self.subTest(problem=problem), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / 'origen.sqlite3'
                if problem == 'invalid':
                    source.write_text('archivo de prueba', encoding='utf-8')
                if problem == 'schema':
                    with closing(Store(source)) as store, store.db:
                        store.db.execute('CREATE TABLE unexpected_source(id INTEGER PRIMARY KEY)')
                token = secrets.token_hex(8)
                database = f'sefel_test_provision_{token}'
                runtime, report = root / 'entorno.json', root / 'informe.json'
                with self.assertRaises((ValueError, sqlite3.DatabaseError)):
                    provision(source, self.config, database, runtime, report)
                self.assertFalse(runtime.exists())
                self.assertFalse(report.exists())
                with closing(self.admin()) as admin, admin.cursor() as cursor:
                    cursor.execute('SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (database,))
                    self.assertIsNone(cursor.fetchone())

                valid = root / 'valido.sqlite3'
                with closing(Store(valid)) as store, store.db:
                    store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa de recuperación')")
                self.assertEqual(provision_test_database(self, valid, self.config, token, runtime, report), database)
                self.assertTrue(runtime.exists())
                self.assertEqual(json.loads(report.read_text(encoding='utf-8'))['status'],
                                 'IMPORTED_VERIFIED_NOT_CUTOVER')
                with closing(Connection({**self.config, 'database': database})) as db:
                    self.assertEqual(db.execute('SELECT name FROM company').fetchone()['name'],
                                     'Empresa de recuperación')

    def empty_database(self):
        token = secrets.token_hex(6)
        config = dict(self.config, database='sefel_test_artifact_' + token)
        with closing(self.admin()) as admin, admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}`")
        self.addCleanup(drop_created_database, config.copy(), 'artifact', token)
        return config

    def test_restore_verifies_destination_with_streamed_rows(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origen.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id,name) VALUES(1,'Empresa sintética')")

            read = Connection.stream_rows
            with patch.object(Connection, 'stream_rows', autospec=True, side_effect=read) as streamed:
                report = migrate(source, config, root / 'restore.json')
            self.assertEqual({call.args[1] for call in streamed.call_args_list},
                             {f'SELECT * FROM `{name}`' for name in report['tables']})
            self.assertEqual(report['tables']['company']['count'], 1)
            self.assertTrue(report['tables']['company']['matched'])

    def test_rejects_report_paths_that_are_already_occupied(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origen.sqlite3'
            with closing(Store(source)):
                pass
            original = source.read_bytes()
            existing = root / 'informe-anterior.json'
            existing.write_text('informe anterior', encoding='utf-8')
            for occupied in (source, existing):
                with self.subTest(file=occupied.name), self.assertRaises(FileExistsError):
                    migrate(source, config, occupied)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(existing.read_text(encoding='utf-8'), 'informe anterior')
            self.assertEqual(list(root.glob('*-antes-mariadb-*.sqlite3')), [])

            incomplete = root / 'informe-fallido.json'
            invalid = root / 'no-es-sqlite.db'
            invalid.write_text('archivo de prueba', encoding='utf-8')
            with self.assertRaises(sqlite3.DatabaseError):
                migrate(invalid, config, incomplete)
            self.assertFalse(incomplete.exists())
            with closing(Connection(config)) as db:
                self.assertFalse(db.execute('SHOW TABLES').fetchall())

    def test_restore_uses_supported_constraints_instead_of_local_indexes(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origen.sqlite3'
            password = secrets.token_urlsafe(20)
            email = 'contacto@example.test'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', password)
                store.actor = 'fixture_owner'
                first = store.save_contact('Cliente', 'CLI-ORIG', 'Contacto original', email=email)
                with store.db:
                    store.db.execute('CREATE UNIQUE INDEX local_contact_email ON contacts(email)')
            original = source.read_bytes()

            report = migrate(source, config, root / 'restore.json')
            self.assertEqual(report['tables']['contacts']['count'], 1)
            self.assertEqual(source.read_bytes(), original)

            with closing(MariaStore(config, root / 'cache')) as store:
                store.login('fixture_owner', password)
                second = store.save_contact('Cliente', 'CLI-NUEVO', 'Segundo contacto', email=email)
                contacts = store.contacts('Cliente')
                self.assertEqual({row['id']: row['email'] for row in contacts},
                                 {first: email, second: email})

    def test_preserves_both_source_backups_when_the_timestamp_matches(self):
        first = self.empty_database()
        second = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # SQLite needs URI escaping for punctuation in directory and file names.
            source = root / 'fuente # 100%.sqlite3'
            with closing(Store(source)) as store, store.db:
                store.db.execute("INSERT INTO company(id, name) VALUES(1, 'Primer estado')")

            with patch('migrate_to_maria.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 4, 10, 0, 0, tzinfo=timezone.utc)
                migrate(source, first, root / 'uno.json')
                previous, = root.glob('*-antes-mariadb-*.sqlite3')
                original = previous.read_bytes()
                with closing(Store(source)) as store, store.db:
                    store.db.execute("UPDATE company SET name='Segundo estado' WHERE id=1")
                migrate(source, second, root / 'dos.json')
            self.assertEqual(previous.read_bytes(), original)
            copies = list(root.glob('*-antes-mariadb-*.sqlite3'))
            self.assertEqual(len(copies), 2)
            names = set()
            for path in copies:
                with closing(sqlite3.connect(path)) as copy:
                    names.add(copy.execute('SELECT name FROM company WHERE id=1').fetchone()[0])
            self.assertEqual(names, {'Primer estado', 'Segundo estado'})

    def test_restore_rejects_incomplete_or_changed_attachments_before_ddl(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory, io.BytesIO() as image:
            root = Path(directory)
            source = root / 'adjuntos.sqlite3'
            report = root / 'restore.json'
            Image.new('RGB', (2, 2)).save(image, format='PNG')
            content = image.getvalue()
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
                store.actor = 'fixture_owner'
                store.seed_demo()
                budget = store.save_budget(None, '2026-12-04', 'Proyecto sintético', 'Cliente sintético')
                store.add_line(budget, store.items()[0]['id'], '1')
                store.issue(budget)
                store.document_bytes(budget, b'%PDF-fixture')
                store.mark_sent(budget)
                project = store.projects()[0]['id']
                store.advance_project(project, 'Proyecto Aprobado')
                expense = store.add_expense(project, 'Material', '2026-12-04', 'Ensayo', '12')
                receipt = store.add_expense_receipt(project, expense, 'comprobante.png', content)
                document = store.add_project_document(project, 'documento.png', content)

            cases = (
                ('changed-receipt', 'comprobante', 'UPDATE expense_receipt_chunks SET content=?', (b'x' * len(content),)),
                ('missing-fragment', 'documento de proyecto', 'DELETE FROM project_document_chunks', ()),
                ('numbered-fragment', 'documento de proyecto', 'UPDATE project_document_chunks SET part_number=1', ()),
                ('wrong-name', 'comprobante', 'UPDATE expense_receipts SET file_name=?', ('comprobante.jpg',)),
                ('wrong-media', 'documento de proyecto', 'UPDATE project_documents SET file_name=?,media_type=?',
                 ('documento.pdf', 'application/pdf')),
            )
            for name, error, statement, values in cases:
                with self.subTest(case=name):
                    invalid_config = self.empty_database()
                    invalid_report = root / f'{name}-report.json'
                    corrupted = root / f'{name}.sqlite3'
                    corrupted.write_bytes(source.read_bytes())
                    with closing(sqlite3.connect(corrupted)) as snapshot, snapshot:
                        snapshot.execute(statement, values)
                    stored = corrupted.read_bytes()
                    with self.assertRaisesRegex(ValueError, error):
                        migrate(corrupted, invalid_config, invalid_report)
                    self.assertFalse(invalid_report.exists())
                    self.assertFalse(list(root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                    self.assertEqual(corrupted.read_bytes(), stored)
                    with closing(Connection(invalid_config)) as connection:
                        self.assertFalse(connection.execute('SHOW TABLES').fetchall())

            migrate(source, config, report)
            with closing(MariaStore(config, root / 'cache')) as store:
                store.actor = 'fixture_owner'
                self.assertEqual(store.expense_receipt(project, expense, receipt)['content'], content)
                self.assertEqual(store.project_document(project, document)['content'], content)

    def test_provision_rejects_conflicting_files_before_creating_a_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'fuente.sqlite3'
            with closing(Store(source)):
                pass
            runtime = root / 'entorno.json'
            for path in (source, runtime):
                with self.subTest(file=path.name), self.assertRaises(FileExistsError):
                    provision(source, self.config, self.config['database'], runtime, path)
                self.assertFalse(runtime.exists())
            with closing(self.admin()) as admin, admin.cursor() as cursor:
                cursor.execute('SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s',
                               (self.config['database'],))
                self.assertIsNone(cursor.fetchone())

    def test_provision_fixture_cleans_a_schema_after_import_fails(self):
        fixture = unittest.TestCase()
        self.addCleanup(fixture.doCleanups)
        token = secrets.token_hex(8)
        database = f'sefel_test_provision_{token}'
        retained = self.empty_database()['database']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'origin.sqlite3'
            with closing(Store(source)):
                pass
            with patch('migrate_to_maria._insert_source_rows', side_effect=RuntimeError('Importación interrumpida')):
                with self.assertRaisesRegex(RuntimeError, 'Importación interrumpida'):
                    provision_test_database(fixture, source, self.config, token,
                                            root / 'runtime.json', root / 'restore.json')

        with closing(self.admin()) as admin, admin.cursor() as cursor:
            query = 'SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN (%s, %s)'
            cursor.execute(query, (database, retained))
            self.assertEqual({row[0] for row in cursor.fetchall()}, {database, retained})
            self.assertTrue(fixture.doCleanups())
            cursor.execute(query, (database, retained))
            self.assertEqual({row[0] for row in cursor.fetchall()}, {retained})

    def test_restore_checks_commitment_payments_before_creating_target_tables(self):
        config = self.empty_database()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'compromisos.sqlite3'
            date = '2026-12-04'
            with closing(Store(source)) as store:
                store.initialize_owner('fixture_owner', secrets.token_urlsafe(20))
                store.actor = 'fixture_owner'
                store.seed_demo()
                projects = []
                for name in ('Obra A', 'Obra B'):
                    budget = store.save_budget(None, date, name, 'Cliente sintético')
                    store.add_line(budget, store.items()[0]['id'], '1')
                    store.issue(budget)
                    store.document_bytes(budget, b'%PDF-fixture')
                    store.mark_sent(budget)
                    project = store.projects()[0]['id']
                    store.advance_project(project, 'Proyecto Aprobado')
                    projects.append(project)
                project, other_project = projects
                commitment = store.add_commitment(project, 'Material', 'Reserva de ensayo', '0.30')
                voided = store.add_expense(project, 'Material', date, 'Anulado', '0.05', commitment_id=commitment)
                store.void_expense(project, voided, 'Ensayo')
                for price in ('0.10', '0.20'):
                    store.add_expense(project, 'Material', date, 'Abono', price, commitment_id=commitment)
                excess = store.add_expense(project, 'Material', date, 'Adicional', '0.01')
                other_category = store.add_expense(project, 'Equipo', date, 'Otra categoría', '0.01')
                foreign_expense = store.add_expense(other_project, 'Material', date, 'Otro proyecto', '0.01')

            cases = (
                ('excess', excess, 'superan el importe'),
                ('other-category', other_category, 'proyecto o categoría'),
                ('other-project', foreign_expense, 'proyecto o categoría'),
            )
            for name, expense, diagnosis in cases:
                with self.subTest(case=name):
                    copy = root / f'{name}.sqlite3'
                    copy.write_bytes(source.read_bytes())
                    with closing(sqlite3.connect(copy)) as snapshot, snapshot:
                        snapshot.execute('INSERT INTO expense_commitments VALUES(?,?)', (expense, commitment))
                    before = copy.read_bytes()
                    target = self.empty_database()
                    report = root / f'{name}.json'
                    with self.assertRaisesRegex(ValueError, diagnosis):
                        migrate(copy, target, report)
                    self.assertFalse(report.exists())
                    self.assertFalse(list(root.glob(f'{name}-antes-mariadb-*.sqlite3')))
                    self.assertEqual(copy.read_bytes(), before)
                    with closing(Connection(target)) as db:
                        self.assertFalse(db.execute('SHOW TABLES').fetchall())

            migrate(source, config, root / 'restored.json')
            with closing(MariaStore(config, root / 'cache')) as store:
                store.actor = 'fixture_owner'
                restored, = store.commitments(project)
                self.assertEqual(restored['paid'], Decimal('0.30'))
                self.assertEqual(restored['outstanding'], Decimal('0'))
