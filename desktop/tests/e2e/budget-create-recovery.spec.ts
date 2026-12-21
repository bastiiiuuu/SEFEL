import { expect, test } from '@playwright/test';

test('permite corregir una creación rechazada y cancelar un envío incierto', async ({ page }) => {
  let attempts = 0;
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
      if (method === 'save_budget') {
        attempts += 1;
        if (attempts === 1) return route.fulfill({ status: 422, json: { detail: 'Fecha inválida' }, headers });
        if (attempts === 2) return route.fulfill({ status: 503, json: { detail: 'Servidor no disponible' }, headers });
      }
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Presupuestos', exact: true }).click();
  await page.getByRole('button', { name: 'Nuevo Presupuesto' }).click();
  const dialog = page.getByRole('dialog', { name: 'Nuevo Presupuesto' });
  await dialog.getByRole('button', { name: 'Crear Presupuesto' }).click();
  expect(attempts).toBe(0);
  await expect(dialog.getByRole('button', { name: 'Cancelar' })).toBeEnabled();
  await dialog.getByLabel('Nombre del Proyecto u Obra *').fill('Obra de prueba');
  await dialog.getByRole('button', { name: 'Crear Presupuesto' }).click();
  await expect(dialog.getByText('Fecha inválida')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Cancelar' })).toBeEnabled();
  await dialog.getByLabel('Fecha *').fill('2026-12-21');
  await dialog.getByRole('button', { name: 'Crear Presupuesto' }).click();
  await expect(dialog.getByText(/el presupuesto podría existir/i)).toBeVisible();
  await dialog.getByRole('button', { name: 'Cancelar' }).click();
  await expect(dialog).toHaveCount(0);
  await page.getByRole('button', { name: 'Nuevo Presupuesto' }).click();
  await expect(dialog.getByRole('button', { name: 'Crear Presupuesto' })).toBeDisabled();
  await expect(dialog.getByRole('button', { name: 'Consultar presupuestos nuevos' })).toBeVisible();
  expect(attempts).toBe(2);
});
