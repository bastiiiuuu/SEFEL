import { expect, test } from '@playwright/test';

test('muestra distribución cuando el catálogo contiene partidas', async ({ page }) => {
  await page.route('https://sefel.example.invalid/**', async route => {
    const req = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS' };
    if (req.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(req.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = req.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'items') json = [{ id: 1, code: 'PAR-1', name: 'Partida de prueba', unit: 'm', active: 1, apu_count: 1 }];
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Reportes', exact: true }).click();
  await page.getByRole('combobox').first().click();
  await page.getByRole('option', { name: /Catálogo de Partidas Constructivas/ }).click();
  await expect(page.getByText('Partida de prueba')).toBeVisible();
  await expect(page.getByText('Sin datos disponibles')).toHaveCount(0);
  await expect(page.locator('canvas').first()).toBeVisible();
});
