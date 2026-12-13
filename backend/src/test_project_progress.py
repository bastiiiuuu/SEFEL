"""Pruebas de la ponderación explícita del avance físico."""
import unittest
from decimal import Decimal

from project_progress import weighted_progress


class WeightedProgressTests(unittest.TestCase):
    def test_uses_unrounded_historical_direct_cost_as_weight(self):
        lines = [
            {'quantity': '2.5', 'unit_price': '100.0001', 'progress': '20'},
            {'quantity': '1', 'unit_price': '250.00025', 'progress': '80'},
        ]
        self.assertEqual(weighted_progress(lines), Decimal('50'))

    def test_unequal_partidas_are_weighted_by_contractual_cost(self):
        lines = [
            {'quantity': '2', 'unit_price': '50', 'progress': '20'},
            {'quantity': '3', 'unit_price': '100', 'progress': '80'},
        ]
        self.assertEqual(weighted_progress(lines), Decimal('65'))

    def test_missing_information_and_zero_weight_do_not_invent_progress(self):
        self.assertIsNone(weighted_progress([]))
        self.assertIsNone(weighted_progress([{'quantity': '1', 'unit_price': '0', 'progress': '0'}]))
        self.assertIsNone(weighted_progress([{'quantity': '1', 'unit_price': '2', 'progress': None}]))

    def test_incomplete_input_does_not_hide_an_invalid_line(self):
        with self.assertRaises(ValueError):
            weighted_progress([
                {'quantity': '1', 'unit_price': '2', 'progress': None},
                {'quantity': '-1', 'unit_price': '1', 'progress': '20'},
            ])

    def test_rejects_invalid_progress_and_non_exact_numbers(self):
        for value in ('-0.01', '100.01', 'NaN', 'Infinity', True, 12.5, 'no'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                weighted_progress([{'quantity': '1', 'unit_price': '1', 'progress': value}])
        for quantity, price in [('-1', '1'), ('1', '-1'), (1.0, '1')]:
            with self.subTest(quantity=quantity, price=price), self.assertRaises(ValueError):
                weighted_progress([{'quantity': quantity, 'unit_price': price, 'progress': '50'}])


if __name__ == '__main__':
    unittest.main()
