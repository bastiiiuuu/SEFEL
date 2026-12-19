import unittest
from decimal import Decimal, ROUND_HALF_UP

from budget_sale_pricing import calculate_classified_sale_pricing, classified_document_lines, percentage_of_direct


class ClassifiedSalePricingTests(unittest.TestCase):
    def test_mixed_components_remove_recoverable_vat_once(self):
        result = calculate_classified_sale_pricing([
            {'category': 'Material', 'partial': '119', 'quantity': '2', 'tax_treatment': 'creditable_included'},
            {'category': 'Mano de obra', 'partial': '50', 'quantity': '2', 'tax_treatment': 'full_cost'},
            {'category': 'Ingeniería', 'partial': '30', 'quantity': '1', 'tax_treatment': 'full_cost'},
        ], '20', '535.50')
        self.assertEqual(result['costs_by_category']['Material'], '200.00')
        self.assertEqual(result['costs_by_category']['Mano de obra'], '100.00')
        self.assertEqual(result['costs_by_category']['Ingeniería'], '30.00')
        self.assertEqual(result['recoverable_purchase_vat'], '38.00')
        self.assertEqual(result['direct_cost'], '330.00')
        self.assertEqual(result['net'], '450.00')
        self.assertEqual(result['vat'], '85.50')
        self.assertEqual(result['profit'], '100.00')
        self.assertEqual(result['gross_total'], '535.50')

    def test_percentages_use_direct_cost_without_altering_amounts(self):
        self.assertEqual(str(percentage_of_direct('20', '330')), '6.06')
        self.assertEqual(str(percentage_of_direct('100', '330')), '30.30')
        self.assertEqual(str(percentage_of_direct('-3', '100')), '-3.00')
        self.assertIsNone(percentage_of_direct('10', '0'))

    def test_automatic_total_does_not_tax_recoverable_input_tax_twice(self):
        result = calculate_classified_sale_pricing([
            {'category': 'Material', 'partial': '119', 'quantity': '1', 'tax_treatment': 'creditable_included'},
            {'category': 'Mano de obra', 'partial': '100', 'quantity': '1', 'tax_treatment': 'full_cost'},
        ], '0', None)
        self.assertEqual(result['direct_cost'], '200.00')
        self.assertEqual(result['gross_total'], '238.00')
        self.assertEqual(result['vat'], '38.00')
        self.assertEqual(result['profit'], '0.00')

    def test_pdf_lines_reconcile_with_direct_cost_for_many_fractional_costs(self):
        lines = [{'quantity': '1', 'components': [{'category': 'Material', 'partial': '0.006', 'tax_treatment': 'full_cost'}]} for _ in range(100)]
        flattened = [{**part, 'quantity': line['quantity']} for line in lines for part in line['components']]
        pricing = calculate_classified_sale_pricing(flattened, '0', None)
        values = classified_document_lines(lines, pricing)
        self.assertEqual(sum(Decimal(row['subtotal']) for row in values), Decimal(pricing['direct_cost']))
        self.assertEqual(Decimal(pricing['direct_cost']), Decimal('0.60'))
        self.assertTrue(all(Decimal(row['subtotal']) >= 0 for row in values))
        for line, row in zip(lines, values):
            self.assertEqual((Decimal(row['unit_price']) * Decimal(line['quantity'])).quantize(Decimal('.01'), rounding=ROUND_HALF_UP), Decimal(row['subtotal']))
        with self.assertRaises(ValueError):
            classified_document_lines(lines, {**pricing, 'direct_cost': '0.61'})

    def test_rejects_invalid_sale_amounts(self):
        for overhead, gross in (('-1', None), ('0', '-1'), ('NaN', None)):
            with self.subTest(overhead=overhead, gross=gross), self.assertRaises(ValueError):
                calculate_classified_sale_pricing([], overhead, gross)

    def test_no_inferred_tax_treatment_or_nonfinite_numbers(self):
        for component in (
            {'category': 'Material', 'partial': '119', 'quantity': '1'},
            {'category': 'Material', 'partial': 'NaN', 'quantity': '1', 'tax_treatment': 'full_cost'},
            {'category': 'Material', 'partial': '119', 'quantity': '0', 'tax_treatment': 'creditable_included'},
        ):
            with self.subTest(component=component), self.assertRaises(ValueError):
                calculate_classified_sale_pricing([component], '0', None)


if __name__ == '__main__':
    unittest.main()
