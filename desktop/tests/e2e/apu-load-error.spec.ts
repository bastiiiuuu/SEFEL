import { expect, test } from '@playwright/test';

test('explica el error del servidor y vuelve a cargar los APU', async ({ page }) => {
  let failing = true;
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision', 'X-SEFEL-Revision': '12' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'apus') {
        if (failing) return route.fulfill({ status: 503, json: { detail: 'Servicio ocupado' }, headers });
        json = [{ id: 1, code: 'APU-1', name: 'Excavación', unit: 'm³', active: 1 }];
      }
      if (method === 'apu_template_cost') json = '0';
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'APU', exact: true }).click();
  const alert = page.getByRole('alert').filter({ hasText: 'No se pudieron cargar los APU' });
  await expect(alert).toContainText('El servicio está temporalmente no disponible', { timeout: 20000 });
  failing = false;
  await alert.getByRole('button', { name: 'Reintentar' }).click();
  await expect(alert).toHaveCount(0);
  await expect(page.getByText('Excavación').first()).toBeVisible();
});
