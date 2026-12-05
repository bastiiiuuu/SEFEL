"""Reconcile approved catalogue prices against the offers recorded at selection."""

from decimal import Decimal, DecimalException

from supplier_pricing import comparison_details


class SupplierPriceSnapshotError(ValueError):
    """A confirmed price does not match its historical offer."""


def supplier_price_change_mismatches(source):
    changes = source.execute("""
        SELECT c.id,c.resource_id,c.supplier_id,c.old_unit,c.new_unit,c.new_price,
               o.resource_id,o.supplier_id,o.package_quantity,o.package_unit,o.published_price,
               o.currency,o.price_basis
        FROM resource_price_changes c LEFT JOIN supplier_price_offers o ON o.id=c.offer_id
        WHERE c.offer_id IS NOT NULL
    """)
    for (change_id, resource_id, supplier_id, old_unit, new_unit, new_price,
         offer_resource_id, offer_supplier_id, package_quantity, package_unit, published_price,
         currency, price_basis) in changes:
        if (resource_id, supplier_id) != (offer_resource_id, offer_supplier_id) or old_unit != new_unit:
            yield change_id
            continue
        # The offer was eligible at selection. Its current supplier and resource status can change.
        offer = {'package_quantity': package_quantity, 'package_unit': package_unit,
                 'published_price': published_price, 'currency': currency, 'price_basis': price_basis,
                 'supplier_active': True}
        try:
            expected = comparison_details(offer, new_unit, resource_active=True)['catalog_price']
            matches = expected is not None and Decimal(new_price) == Decimal(expected)
        except (DecimalException, TypeError, ValueError):
            matches = False
        if not matches:
            yield change_id


def validate_supplier_price_changes(source):
    if next(supplier_price_change_mismatches(source), None) is not None:
        raise SupplierPriceSnapshotError('El origen contiene una selección de precio que no coincide con su oferta.')
