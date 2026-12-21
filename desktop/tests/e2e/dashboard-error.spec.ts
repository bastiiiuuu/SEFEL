import { expect, test } from '@playwright/test';

test('identifica la consulta financiera fallida y permite recuperarla', async ({ page }) => {
  let failing = true;
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision', 'X-SEFEL-Revision': '7' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'active_project_financials') {
        if (failing) return route.fulfill({ status: 503, json: { detail: 'Servicio temporalmente no disponible' }, headers });
        json = { active_projects: 0, has_recorded_expenses: false, planned: '0', actual: '0', committed: '0', balance: '0', available: '0' };
      }
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  const message = page.getByRole('status').filter({ hasText: 'Finanzas de obras:' });
  await expect(message).toContainText('El servicio no está disponible temporalmente.', { timeout: 20000 });
  const balance = page.locator('dl div').filter({ hasText: 'Saldo disponible' });
  await expect(balance.locator('dd')).toHaveText('—');
  failing = false;
  await page.getByRole('button', { name: 'Actualizar', exact: true }).click();
  await expect(message).toHaveCount(0);
  await expect(balance.locator('dd')).not.toHaveText('—');
});
