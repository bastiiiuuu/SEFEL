import io
import unittest

from pypdf import PdfReader

from documents import build_pdf, unit_price_text


def sample_budget(count):
    lines = [
        {'code': f'HIST-{i:06}', 'name': 'Instalación en Ñuble y terminación. ' * 5,
         'unit': 'm²', 'quantity': '100.0000', 'unit_price': '0.0049000098000049',
         'subtotal': '0.49'} for i in range(count)
    ]
    return {'code': 'PRE-000042', 'date': '2026-11-28', 'client': 'Construcción Ñuble ' * 7,
            'project': 'Obra de ensayo', 'lines': lines,
            'total': f'{49 * count // 100}.{49 * count % 100:02d}'}


class DocumentLayoutTests(unittest.TestCase):
    def test_unit_price_keeps_only_needed_decimals(self):
        self.assertEqual(unit_price_text('2000.0000'), '$ 2.000,00')
        self.assertEqual(unit_price_text('0.0049000098000049'), '$ 0,0049000098000049')
        self.assertEqual(unit_price_text('0.4900'), '$ 0,49')

    def test_subcent_cost_and_pagination(self):
        for count in (1, 10, 100, 500):
            with self.subTest(count=count):
                budget = sample_budget(count)
                pages = PdfReader(io.BytesIO(build_pdf(budget))).pages
                page_text = [page.extract_text() for page in pages]
                text = '\n'.join(page_text)
                self.assertIn('Construcción Ñuble', text)
                self.assertIn('COTIZACIÓN', page_text[0])
                self.assertIn('Datos Empresa', page_text[0])
                self.assertIn('Datos Cliente', page_text[0])
                self.assertIn(budget['code'], page_text[0])
                self.assertEqual(text.count('$ 0,0049000098000049'), count)
                self.assertEqual(text.count('$ 0,49'), count + (count == 1))
                self.assertEqual(text.count('TOTAL PRESUPUESTO'), 1)
                for label in ('Firma de la Empresa', 'Firma del Cliente'):
                    self.assertEqual(text.count(label), 1)
                    self.assertGreater(page_text[-1].index(label), page_text[-1].index('TOTAL PRESUPUESTO'))
                headers = ('Ítem', 'Descripción', 'Unid.', 'Cantidad', 'Valor unit.', 'Valor total')
                for page_number, page in enumerate(page_text, start=1):
                    self.assertIn(f'Página {page_number}\n', page)
                    if 'Ítem' in page:
                        positions = [page.index(header) for header in headers]
                        self.assertEqual(positions, sorted(positions))
                self.assertEqual(' '.join(text.split()).count('Instalación en Ñuble y'), count * 5)

    def test_commercial_pdf_shows_overhead_and_profit_percentages(self):
        budget = sample_budget(1)
        budget['sale_pricing'] = {
            'direct_cost': '100.00', 'overhead': '12.00', 'profit': '15.00',
            'net': '127.00', 'vat': '24.13', 'gross_total': '151.13',
        }
        text = PdfReader(io.BytesIO(build_pdf(budget))).pages[0].extract_text()
        for value in ('GG', '12 %', 'UTILIDAD', '15 %', 'IVA 19 %', '151,13'):
            self.assertIn(value, text)
        budget['sale_pricing'].update(direct_cost='0.00', overhead='0.00', profit='0.00')
        self.assertTrue(build_pdf(budget).startswith(b'%PDF-'))

    def test_large_subtotals_and_total_generate(self):
        budget = sample_budget(1)
        maximum = '1000000000000000000000000000000000000.00'
        budget['lines'][0].update(quantity='1000000000', unit_price='1000000000000000000000000000',
                                  subtotal=maximum)
        budget['total'] = maximum
        text = PdfReader(io.BytesIO(build_pdf(budget))).pages[0].extract_text()
        self.assertIn('TOTAL PRESUPUESTO', text)
        self.assertIn('$ 1.000.000.000.000.000.000.000.000.000.000.000.000,00', ' '.join(text.split()))
