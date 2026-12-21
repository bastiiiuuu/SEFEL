import { expect, test } from '@playwright/test';

test('el presupuesto con partidas muestra su distribución y sus importes', async ({ page }) => {
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Budget-Revision', 'X-SEFEL-Budget-Revision': '1' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'budget_summaries') json = [{ id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente', status: 'Emitido', total: '236080' }];
      if (method === 'lines') json = [{ id: 1, budget_id: 7, item_id: 2, code: 'PAR-2', name: 'Pintura de prueba', unit: 'm²', quantity: '40', unit_price: '5902', subtotal: '236080', breakdown: '[]' }];
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Reportes', exact: true }).click();
  await page.getByRole('combobox').first().click();
  await page.getByRole('option', { name: /Presupuesto Detallado y Cubicaciones/ }).click();
  await page.getByRole('combobox').nth(1).click();
  await page.getByRole('option', { name: /PRE-7/ }).click();
  await expect(page.getByText('Pintura de prueba')).toBeVisible();
  await expect(page.getByText('$ 236.080,00')).toBeVisible();
  await expect(page.getByText('Sin datos disponibles')).toHaveCount(0);
  await expect(page.locator('canvas').first()).toBeVisible();
});
