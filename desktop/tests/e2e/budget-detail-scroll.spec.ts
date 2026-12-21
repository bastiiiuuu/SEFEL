import { expect, test } from '@playwright/test';

test('el detalle del presupuesto cabe y permite llegar a las partidas en una pantalla pequeña', async ({ page }) => {
  await page.setViewportSize({ width: 800, height: 600 });
  const budget = { id: 17, code: 'PRE-000017', date: '2026-12-21', project: 'Obra de prueba', client: 'Cliente de prueba', status: 'En elaboración', total: '0' };
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision, X-SEFEL-Budget-Revision', 'X-SEFEL-Revision': '12', 'X-SEFEL-Budget-Revision': '1' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'budget_summaries') json = [budget];
      if (method === 'budget') json = budget;
      if (method === 'budget_project') json = null;
      if (method === 'total') json = '0';
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Presupuestos', exact: true }).click();
  await page.getByRole('button', { name: 'Abrir', exact: true }).click();
  const card = page.getByRole('button', { name: 'Cerrar detalle de presupuesto' }).locator('xpath=../..');
  await expect(card).toBeVisible();
  const dimensions = await card.evaluate(el => ({ top: el.getBoundingClientRect().top, bottom: el.getBoundingClientRect().bottom, client: el.clientHeight, scroll: el.scrollHeight }));
  expect(dimensions.top).toBeGreaterThanOrEqual(0);
  expect(dimensions.bottom).toBeLessThanOrEqual(600);
  expect(dimensions.scroll).toBeGreaterThan(dimensions.client);
  await card.evaluate(el => { el.scrollTop = el.scrollHeight; });
  await expect(page.getByRole('button', { name: 'Cubicar' })).toBeInViewport();
});
