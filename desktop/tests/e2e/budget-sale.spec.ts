import { expect, test, type Page } from '@playwright/test';

class BudgetSalePage {
  constructor(private readonly page: Page) {}

  async openWithTestServer(taxMode = false) {
    let updated = false;
    let taxTreatment: string | null = null;
    let issued = false;
    await this.page.route('https://fonts.googleapis.com/**', (route) => route.abort());
    await this.page.route('https://sefel.example.invalid/**', async (route) => {
      const request = route.request();
      const headers: Record<string, string> = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision, X-SEFEL-Budget-Revision', 'X-SEFEL-Revision': '1' };
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const path = new URL(request.url()).pathname;
      let json: unknown = [];
      if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
      else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
      else if (path.endsWith('/call')) {
        const { method, args } = request.postDataJSON();
        if (method === 'role') json = 'Administrador principal';
        if (method === 'items') json = [{ id: 11, code: 'PAR-001', name: 'Excavación', unit: 'm3', active: 1 }, { id: 12, code: 'PAR-002', name: 'Pintura', unit: 'm2', active: 1 }];
        if (method === 'client_capabilities') json = ['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1', ...(taxMode ? ['budget-tax-components-v1', 'quote-validity-explicit-v1'] : [])];
        if (method === 'budget_summaries') json = [{ id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', status: issued ? 'Emitido' : 'En elaboración', total: { $decimal: '80000.00' } }];
        if (method === 'budget') json = { id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', client_id: null, status: issued ? 'Emitido' : 'En elaboración', issued_at: null, client_snapshot: {} };
        if (method === 'lines') json = taxMode ? [{ id: 31, budget_id: 7, item_id: 11, code: 'PAR-001', name: 'Excavación', unit: 'm3', quantity: '1', unit_price: '80000.00', subtotal: '80000.00', breakdown: '[]' }] : [];
        if (method === 'total') json = { $decimal: '80000.00' };
        if (method === 'budget_project') json = null;
        if (method === 'budget_tax_components') json = [{ id: 5, name: 'Arena', category: 'Material', tax_treatment: taxTreatment }];
        if (method === 'set_budget_component_tax') {
          expect(request.headers()['if-match']).toBe('budget-r1');
          expect(args).toEqual([7, 5, 'creditable_included']);
          taxTreatment = args[2];
          json = null;
        }
        if (method === 'issue_classified_with_validity') {
          expect(args).toEqual([7, '2026-12-18', 7]);
          expect(request.headers()['if-match']).toBe('budget-r2');
          issued = true;
          json = null;
        }
        if (method === 'budget_sale_pricing') json = taxMode && !taxTreatment ? null : updated
          ? { direct_cost: '80000.00', overhead: '5000.00', profit: '115000.00', net: '200000.00', vat: '38000.00', gross_total: '238000.00', vat_rate: '0.19', gross_override: '238000.00' }
          : { direct_cost: '80000.00', overhead: '5000.00', profit: '15000.00', net: '100000.00', vat: '19000.00', gross_total: '119000.00', vat_rate: '0.19', gross_override: '119000.00' };
        if (method === 'set_budget_sale_pricing') {
          expect(request.headers()['if-match']).toBe(taxMode ? 'budget-r2' : 'budget-r1');
          expect(args).toEqual([7, '238000.00', '5000.00']);
          updated = true;
          json = 1;
        }
        headers['X-SEFEL-Budget-Revision'] = issued ? 'budget-r3' : updated ? (taxMode ? 'budget-r3' : 'budget-r2') : (taxTreatment ? 'budget-r2' : 'budget-r1');
      }
      return route.fulfill({ json, headers });
    });
    await this.page.goto('/login', { waitUntil: 'domcontentloaded' });
    await this.page.getByLabel('Usuario o RUT Chileno').fill('admin');
    await this.page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
    await this.page.getByRole('button', { name: 'Iniciar sesión' }).click();
    await this.page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Presupuestos', exact: true }).click();
    await this.page.getByRole('button', { name: /abrir/i }).click();
  }
}

test('guarda el total con IVA y muestra el desglose devuelto por el servidor', async ({ page }) => {
  const budget = new BudgetSalePage(page);
  await budget.openWithTestServer();
  const pricing = page.getByRole('region', { name: 'Precio de venta' });
  await expect(pricing.getByText('$ 119.000,00')).toBeVisible();
  await pricing.getByRole('button', { name: 'Editar precio de venta' }).click();
  await pricing.getByLabel('Total a cobrar con IVA incluido').fill('238000,00');
  await pricing.getByRole('button', { name: 'Guardar precio' }).click();
  await expect(pricing.getByText('Precio de venta guardado.')).toBeVisible();
  await expect(pricing.getByText('$ 238.000,00')).toBeVisible();
  await pricing.getByText('Ver desglose de costos e IVA').click();
  await expect(pricing.getByText('$ 38.000,00')).toBeVisible();
});

test('encuentra partidas activas por nombre y código al preparar un presupuesto', async ({ page }) => {
  const budget = new BudgetSalePage(page);
  await budget.openWithTestServer();
  const search = page.getByLabel('Buscar partida por nombre o código');
  await search.fill('PAR-002');
  await page.getByRole('combobox').last().click();
  await expect(page.getByRole('option', { name: /PAR-002.*Pintura/ })).toBeVisible();
  await expect(page.getByRole('option', { name: /Excavación/ })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await search.fill('excavación');
  await page.getByRole('combobox').last().click();
  await expect(page.getByRole('option', { name: /PAR-001.*Excavación/ })).toBeVisible();
});

test('clasifica el IVA antes de editar el precio de venta', async ({ page }) => {
  const budget = new BudgetSalePage(page);
  await budget.openWithTestServer(true);
  await expect(page.getByText('Para calcular el precio, revisa los costos pendientes.')).toBeVisible();
  await page.getByText(/Revisar IVA de los costos/).click();
  await page.getByLabel('Tratamiento de IVA: Arena').selectOption('creditable_included');
  const pricing = page.getByRole('region', { name: 'Precio de venta' });
  await expect(pricing.getByText('$ 119.000,00')).toBeVisible();
  await pricing.getByRole('button', { name: 'Editar precio de venta' }).click();
  await pricing.getByLabel('Total a cobrar con IVA incluido').fill('238000,00');
  await pricing.getByRole('button', { name: 'Guardar precio' }).click();
  await expect(pricing.getByText('$ 238.000,00')).toBeVisible();
});

test('confirma y envía la vigencia antes de emitir', async ({ page }) => {
  const budget = new BudgetSalePage(page);
  await budget.openWithTestServer(true);
  await page.getByText(/Revisar IVA de los costos/).click();
  await page.getByLabel('Tratamiento de IVA: Arena').selectOption('creditable_included');
  await expect(page.getByRole('region', { name: 'Precio de venta' })).toBeVisible();
  await expect(page.getByLabel('Vigencia en días')).toHaveValue('7');
  await page.getByRole('button', { name: 'Emitir Presupuesto' }).click();
  const dialog = page.getByRole('dialog', { name: 'Confirmar Emisión Oficial' });
  await expect(dialog.getByText(/válida por 7 días desde 2026-12-18/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Emitir Presupuesto' }).click();
  await expect(page.getByText(/Presupuesto emitido e inmutable/).first()).toBeVisible();
});
