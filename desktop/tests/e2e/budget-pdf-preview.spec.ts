import { expect, test } from '@playwright/test';

function samplePdf(): string {
  const stream = 'BT /F1 24 Tf 40 180 Td (SEFEL prueba) Tj ET';
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 6 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 6 0 R >> >> /Contents 5 0 R >>',
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  let pdf = '%PDF-1.4\n';
  const offsets = [0];
  for (const [index, object] of objects.entries()) {
    offsets.push(Buffer.byteLength(pdf));
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  }
  const xref = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${offsets.length}\n0000000000 65535 f \n`;
  for (const offset of offsets.slice(1)) pdf += `${String(offset).padStart(10, '0')} 00000 n \n`;
  return Buffer.from(`${pdf}trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`).toString('base64');
}

test('visualiza las páginas del PDF emitido sin modificarlo', async ({ page }) => {
  await page.route('https://fonts.googleapis.com/**', route => route.abort());
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers: Record<string, string> = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision, X-SEFEL-Budget-Revision', 'X-SEFEL-Revision': '1', 'X-SEFEL-Budget-Revision': 'budget-r1' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    else if (path.endsWith('/login')) json = { token: 'test-token', account: 'admin', expires_in: 300 };
    else if (path.endsWith('/call')) {
      const { method } = request.postDataJSON();
      if (method === 'role') json = 'Administrador principal';
      if (method === 'budget_summaries') json = [{ id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', status: 'Emitido', total: { $decimal: '80000' } }];
      if (method === 'budget') json = { id: 7, code: 'PRE-7', date: '2026-12-18', project: 'Obra de prueba', client: 'Cliente de prueba', status: 'Emitido', issued_at: '2026-12-18', client_snapshot: {} };
      if (method === 'total') json = { $decimal: '80000' };
      if (method === 'budget_project') json = null;
      if (method === 'document_bytes') json = { $bytes: samplePdf() };
    }
    return route.fulfill({ json, headers });
  });
  await page.goto('/login', { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Usuario o RUT Chileno').fill('admin');
  await page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Presupuestos', exact: true }).click();
  await page.getByRole('button', { name: /abrir/i }).click();
  await page.getByRole('button', { name: 'Ver PDF', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Vista previa del PDF' });
  await expect(dialog.getByText('Página 1 de 2')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Siguiente' })).toBeEnabled();
  const canvas = dialog.locator('canvas');
  await expect(canvas).toBeVisible();
  expect(await canvas.evaluate((element: HTMLCanvasElement) => {
    const pixels = element.getContext('2d')?.getImageData(0, 0, element.width, element.height).data;
    if (!pixels) return false;
    for (let i = 0; i < pixels.length; i += 4) if (pixels[i] < 100 && pixels[i + 3] > 0) return true;
    return false;
  })).toBe(true);
  await dialog.getByRole('button', { name: 'Siguiente' }).click();
  await expect(dialog.getByText('Página 2 de 2')).toBeVisible();
  await dialog.getByRole('button', { name: 'Cerrar diálogo' }).click();
  await expect(dialog).not.toBeVisible();
});
