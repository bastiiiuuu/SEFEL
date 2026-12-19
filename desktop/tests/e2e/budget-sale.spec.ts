import { expect, test, type Page } from '@playwright/test';

class BudgetSalePage {
  constructor(private readonly page: Page) {}

  async openWithTestServer() {
    let updated = false;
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
        if (method === 'client_capabilities') json = ['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1'];
        if (method === 'budget_summaries') json = [{ id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', status: 'En elaboración', total: { $decimal: '80000.00' } }];
        if (method === 'budget') json = { id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', client_id: null, status: 'En elaboración', issued_at: null, client_snapshot: {} };
        if (method === 'lines') json = [];
        if (method === 'total') json = { $decimal: '80000.00' };
        if (method === 'budget_project') json = null;
        if (method === 'budget_sale_pricing') json = updated
          ? { direct_cost: '80000.00', overhead: '5000.00', profit: '115000.00', net: '200000.00', vat: '38000.00', gross_total: '238000.00', vat_rate: '0.19', gross_override: '238000.00' }
          : { direct_cost: '80000.00', overhead: '5000.00', profit: '15000.00', net: '100000.00', vat: '19000.00', gross_total: '119000.00', vat_rate: '0.19', gross_override: '119000.00' };
        if (method === 'set_budget_sale_pricing') {
          expect(request.headers()['if-match']).toBe('budget-r1');
          expect(args).toEqual([7, '238000.00', '5000.00']);
          updated = true;
          json = 1;
        }
        headers['X-SEFEL-Budget-Revision'] = updated ? 'budget-r2' : 'budget-r1';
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
  await expect(pricing.getByText('$ 38.000,00')).toBeVisible();
});
