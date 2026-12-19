import { expect, test } from '@playwright/test';

test('finalizar exige dos confirmaciones y corregir requiere motivo', async ({ page }) => {
  let state = 'Proyecto en Ejecución';
  const writes: unknown[][] = [];
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision', 'X-SEFEL-Revision': '1' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method, args } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'projects') json = [{ id: 1, budget_id: 7, code: 'PRE-7', project_code: 'OBR-1', project: 'Obra de prueba', client: 'Cliente de prueba', state, updated_at: '2026-12-18' }];
      if (method === 'advance_project') { writes.push(args); state = args[1]; json = null; }
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login');
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Proyectos', exact: true }).click();
  await page.getByRole('button', { name: 'Control Financiero' }).click();
  await page.getByRole('button', { name: 'Avanzar Estado' }).click();
  await page.getByRole('dialog', { name: 'Avanzar Estado del Proyecto' }).getByRole('button', { name: 'Avanzar Estado' }).click();
  const finalDialog = page.getByRole('dialog', { name: 'Confirmar cierre del proyecto' });
  await expect(finalDialog).toBeVisible();
  expect(writes).toHaveLength(0);
  await finalDialog.getByRole('button', { name: 'Sí, finalizar proyecto' }).click();
  await expect.poll(() => writes.length).toBe(1);
  expect(writes[0]).toEqual([1, 'Proyecto Finalizado']);
  await page.getByRole('button', { name: 'Corregir estado' }).click();
  const reverse = page.getByRole('dialog', { name: 'Corregir estado del proyecto' });
  await expect(reverse.getByRole('button', { name: 'Confirmar corrección' })).toBeDisabled();
  await reverse.getByLabel('Motivo de la corrección').fill('Cierre accidental');
  await reverse.getByRole('button', { name: 'Confirmar corrección' }).click();
  await expect.poll(() => writes.length).toBe(2);
  expect(writes[1]).toEqual([1, 'Proyecto en Ejecución', 'Cierre accidental']);
});
