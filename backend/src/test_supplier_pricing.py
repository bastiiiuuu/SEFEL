import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from core import Store
from documents import build_pdf
from maria_store import MariaStore
from migrate_to_maria import migrate


class SupplierPricingCases:
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / 'source.sqlite3'
        with closing(Store(self.path)) as store:
            with store.db:
                for name, role in (('manager', 'Cargo Mayor'), ('terrain', 'Jefe de Terreno'),
                                   ('technical', 'Administrador')):
                    store.db.execute('INSERT INTO users(name,salt,digest,iterations,role) VALUES(?,?,?,?,?)',
                                     (name, b'0', b'0', 1000, role))
            store.actor = 'manager'
            self.supplier_a = store.save_contact('Proveedor', 'PRO-A', 'Proveedor A')
            self.supplier_b = store.save_contact('Proveedor', 'PRO-B', 'Proveedor B')
            self.rid = store.save_resource('REC-A', 'Arena', 'Material', 'kg', '100')
            self.iid = store.save_item('PAR-A', 'Partida sintética', 'Descripción', 'm2')
            store.set_component(self.iid, self.rid, '1')
            self.original = self.make_budget(store, 'Original')
            self.draft = self.make_budget(store, 'Cotización en curso')
            store.issue(self.original)
            self.pdf = store.document_bytes(self.original, build_pdf(store.customer_document(self.original)))
        self.prepare_storage()

    def connect(self):
        store = self.open_store()
        store.actor = 'manager'
        return closing(store)

    def make_budget(self, store, project):
        bid = store.save_budget(None, '2026-11-24', project, 'Cliente ficticio')
        store.add_line(bid, self.iid, '2')
        return bid

    def offer(self, store, supplier=None, *, quantity='500', unit='g', price='60', currency='CLP', basis='total'):
        return store.record_supplier_offer(
            self.rid, self.supplier_a if supplier is None else supplier, 'SKU-1', 'Cotización sintética',
            '2026-11-24', quantity, unit, price, currency, basis, 'Retiro en local',
        )

    def test_comparison_separates_monetary_bases_and_preview_is_read_only(self):
        with self.connect() as store:
            offer_a = self.offer(store)
            offer_b = self.offer(store, self.supplier_b, quantity='2', unit='kg', price='220')
            dollars = self.offer(store, currency='usd')
            incompatible = self.offer(store, unit='un')
            unknown = self.offer(store, basis='sin_confirmar')
            net = self.offer(store, basis='neto')
            offers = {row['id']: row for row in store.supplier_offers(self.rid)}
            self.assertEqual(offers[offer_a]['normalized_price'], '120')
            self.assertEqual(offers[offer_b]['normalized_price'], '110')
            self.assertEqual(offers[offer_a]['comparison_key'], offers[offer_b]['comparison_key'])
            self.assertNotEqual(offers[net]['comparison_key'], offers[offer_a]['comparison_key'])
            self.assertEqual(offers[dollars]['comparison_key'], ['USD', 'total', 'kg'])
            self.assertEqual(offers[incompatible]['status'], 'unidad_incompatible')
            self.assertEqual(offers[unknown]['status'], 'base_sin_confirmar')
            for offer_id in (dollars, incompatible, unknown):
                with self.assertRaisesRegex(ValueError, 'no se puede usar'):
                    store.apply_supplier_offer(self.rid, offer_id, 'kg', '100')
            impact = store.supplier_offer_impact(self.rid, offer_b)
            self.assertEqual(impact['delta'], Decimal('10'))
            self.assertEqual([row['id'] for row in impact['affected_draft_budgets']], [self.draft])
            self.assertEqual(Decimal(store.resources()[0]['price']), Decimal('100'))
            self.assertEqual(store.resource_price_changes(self.rid), [])

    def test_area_and_volume_aliases_preserve_prices_and_report_the_catalog_unit(self):
        with self.connect() as store:
            for catalog_unit, quoted_unit in (('m2', 'm²'), ('m³', 'm3')):
                with self.subTest(catalog_unit=catalog_unit):
                    rid = store.save_resource(None, 'Recurso de ensayo', 'Material', catalog_unit, '90')
                    offer = store.record_supplier_offer(
                        rid, self.supplier_a, 'SKU-ALIAS', 'Cotización sintética',
                        '2026-12-04', '2', quoted_unit, '240', 'CLP', 'total',
                    )
                    incompatible = store.record_supplier_offer(
                        rid, self.supplier_b, 'SKU-INCOMPATIBLE', 'Cotización sintética',
                        '2026-12-04', '2', 'kg', '240', 'CLP', 'total',
                    )
                    comparison = {row['id']: row for row in store.supplier_offers(rid)}
                    self.assertEqual(comparison[offer]['package_unit'], quoted_unit)
                    self.assertEqual(comparison[offer]['target_unit'], catalog_unit)
                    self.assertEqual(comparison[offer]['comparison_key'], ['CLP', 'total', catalog_unit])
                    self.assertEqual(comparison[offer]['normalized_price'], '120')
                    self.assertEqual(comparison[incompatible]['status'], 'unidad_incompatible')
                    self.assertEqual(store.supplier_offer_impact(rid, offer)['current_master_price'], Decimal('90'))

    def test_selection_is_atomic_and_preserves_existing_budget_snapshots(self):
        with self.connect() as store:
            offer = self.offer(store)
            with patch.object(store, 'event', side_effect=RuntimeError('Fallo sintético')):
                with self.assertRaises(RuntimeError):
                    store.apply_supplier_offer(self.rid, offer, 'kg', '100')
            self.assertEqual(Decimal(store.resources()[0]['price']), Decimal('100'))
            self.assertEqual(store.resource_price_changes(self.rid), [])
            change = store.apply_supplier_offer(self.rid, offer, 'kg', '100', 'Oferta seleccionada')
            entry, = store.resource_price_changes(self.rid)
            self.assertEqual((entry['id'], entry['offer_id'], entry['old_price'], entry['new_price']),
                             (change, offer, '100', '120.0000'))
            self.assertEqual((entry['supplier_id'], entry['changed_by'], entry['reason']),
                             (self.supplier_a, 'manager', 'Oferta seleccionada'))
            self.assertEqual(store.resources()[0]['supplier_id'], self.supplier_a)
            self.assertEqual(store.total(self.original), Decimal('200.00'))
            self.assertEqual(store.total(self.draft), Decimal('200.00'))
            self.assertEqual(store.document_bytes(self.original), self.pdf)
            self.assertEqual(store.total(self.make_budget(store, 'Presupuesto nuevo')), Decimal('240.00'))
            store.save_resource('REC-A', 'Arena', 'Material', 'kg', '121', rid=self.rid, supplier_id=self.supplier_a)
            manual = store.resource_price_changes(self.rid)[0]
            self.assertEqual((manual['old_price'], manual['new_price'], manual['source'], manual['offer_id']),
                             ('120.0000', '121', 'Edición manual', None))
            for statement, identifier in (
                ('DELETE FROM supplier_price_offers WHERE id=?', offer),
                ('DELETE FROM resource_price_changes WHERE id=?', change),
            ):
                with self.assertRaisesRegex((ValueError, sqlite3.IntegrityError), 'inmutable'), store.db:
                    store.db.execute(statement, (identifier,))

    def test_permissions_supplier_state_and_unit_are_rechecked(self):
        with self.connect() as store:
            offer = self.offer(store)
            for actor in ('terrain', 'technical'):
                store.actor = actor
                for operation in (lambda: self.offer(store), lambda: store.supplier_offers(self.rid),
                                  lambda: store.supplier_offer_impact(self.rid, offer),
                                  lambda: store.apply_supplier_offer(self.rid, offer, 'kg', '100'),
                                  lambda: store.resource_price_changes(self.rid)):
                    with self.assertRaises(PermissionError):
                        operation()
            store.actor = 'manager'
            with self.assertRaisesRegex(ValueError, 'Actualiza'):
                store.apply_supplier_offer(self.rid, offer, 'g', '100')
            store.save_contact('Proveedor', 'PRO-A', 'Proveedor A', active=False, cid=self.supplier_a)
            self.assertEqual(store.supplier_offers(self.rid)[0]['status'], 'inactiva')
            with self.assertRaisesRegex(ValueError, 'no se puede usar'):
                store.apply_supplier_offer(self.rid, offer, 'kg', '100')

    def test_concurrent_selection_rejects_the_second_stale_price(self):
        with self.connect() as store:
            offers = [self.offer(store), self.offer(store, self.supplier_b, price='65')]
        barrier = Barrier(2)

        def apply(offer):
            barrier.wait(timeout=10)
            with self.connect() as store:
                try:
                    return store.apply_supplier_offer(self.rid, offer, 'kg', '100')
                except ValueError as error:
                    if 'Actualiza' not in str(error):
                        raise
                    return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(apply, offers))
        self.assertEqual(results.count(None), 1)
        with self.connect() as store:
            entry, = store.resource_price_changes(self.rid)
            self.assertEqual(entry['id'], next(result for result in results if result is not None))
            self.assertEqual(store.total(self.original), Decimal('200.00'))


class SQLiteSupplierPricingTests(SupplierPricingCases, unittest.TestCase):
    def prepare_storage(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('DROP TABLE resource_price_changes')
            connection.execute('DROP TABLE supplier_price_offers')

    def open_store(self):
        return Store(self.path)


@unittest.skipUnless(os.environ.get('SEFEL_MARIA_TEST_CONFIG'), 'Requiere MariaDB aislada')
class MariaSupplierPricingTests(SupplierPricingCases, unittest.TestCase):
    def new_database(self):
        import pymysql

        config = json.loads(Path(os.environ['SEFEL_MARIA_TEST_CONFIG']).read_text(encoding='utf-8-sig'))
        self.assertEqual(config['host'], '127.0.0.1')
        self.assertTrue(config['database'].startswith('sefel_test_'))
        token = secrets.token_hex(8)
        config['database'] = 'sefel_test_suppliers_' + token
        connection = pymysql.connect(host=config['host'], port=config['port'], user=config['user'],
                                     password=config['password'], autocommit=True)
        with connection, connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{config['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
        from test_database_cleanup import drop_created_database
        self.addCleanup(drop_created_database, config.copy(), 'suppliers', token)
        return config

    def prepare_storage(self):
        self.config = self.new_database()
        migrate(self.path, self.config, self.root / 'migration.json')

    def open_store(self):
        return MariaStore(self.config, self.root / 'cache')

    def test_backup_rejects_missing_price_history_and_leaves_no_partial_file(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE resource_price_changes')
            destination = self.root / 'incomplete.sqlite3'
            with self.assertRaisesRegex(ValueError, 'Faltan tablas: resource_price_changes'):
                store.backup(destination)
            self.assertFalse(destination.exists())

    def test_restore_reconciles_approved_catalog_prices_with_historical_offers(self):
        import pymysql

        backup = self.root / 'price-backup.sqlite3'
        with self.connect() as store:
            offer = self.offer(store)
            change = store.apply_supplier_offer(self.rid, offer, 'kg', '100')
            store.save_resource('REC-A', 'Arena', 'Material', 'g', '5', rid=self.rid)
            store.save_contact('Proveedor', 'PRO-A', 'Proveedor retirado', active=False, cid=self.supplier_a)
            expected_history = store.resource_price_changes(self.rid)
            store.backup(backup)

        for field, value in (('new_price', '130'), ('supplier_id', self.supplier_b)):
            with self.subTest(field=field):
                snapshot = self.root / f'wrong-{field}.sqlite3'
                snapshot.write_bytes(backup.read_bytes())
                with closing(sqlite3.connect(snapshot)) as source, source:
                    source.execute('DROP TRIGGER keep_resource_price_changes_update')
                    source.execute(f'UPDATE resource_price_changes SET {field}=? WHERE id=?', (value, change))
                    self.assertEqual(source.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                    self.assertEqual(source.execute('PRAGMA foreign_key_check').fetchall(), [])

                target = self.new_database()
                report = self.root / f'wrong-{field}.json'
                with self.assertRaisesRegex(ValueError, 'selección de precio'):
                    migrate(snapshot, target, report)
                self.assertFalse(report.exists())
                with closing(pymysql.connect(**target)) as connection, connection.cursor() as cursor:
                    cursor.execute('SHOW TABLES')
                    self.assertEqual(cursor.fetchall(), ())

        target = self.new_database()
        migrate(backup, target, self.root / 'price-restore.json')
        with closing(MariaStore(target, self.root / 'restored-prices')) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.resource_price_changes(self.rid), expected_history)
            self.assertEqual(restored.document_bytes(self.original), self.pdf)

    def test_reapply_migration_and_restore_approved_cost_and_offers(self):
        with self.connect() as store:
            store.db.execute('DROP TABLE resource_price_changes')
            store.db.execute('DROP TABLE supplier_price_offers')
            script = Path(__file__).resolve().parents[2] / 'database' / '007_supplier_pricing.sql'
            statements = [statement for statement in script.read_text(encoding='utf-8').split(';') if statement.strip()]
            for statement in statements:
                store.db.execute(statement)
            offer = self.offer(store)
            store.apply_supplier_offer(self.rid, offer, 'kg', '100')
            offers, changes = store.supplier_offers(self.rid), store.resource_price_changes(self.rid)
            for statement in statements:
                store.db.execute(statement)
            backup = self.root / 'backup.sqlite3'
            store.backup(backup)
        with closing(Store(backup)) as restored:
            restored.actor = 'manager'
            self.assertEqual(restored.supplier_offers(self.rid), offers)
            self.assertEqual(restored.resource_price_changes(self.rid), changes)
            self.assertEqual(restored.document_bytes(self.original), self.pdf)
