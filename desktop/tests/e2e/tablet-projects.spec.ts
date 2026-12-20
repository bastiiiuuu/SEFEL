import { expect, test, type Page } from '@playwright/test';

class FieldManagerPage {
  constructor(private readonly page: Page, public failCosts = false, public projectState = 'Proyecto en Ejecución') {}

  async signInWithTestServer() {
    const entries: { id: number; project_id: number; author: string; created_at: string; body: string }[] = [];
    const attachments: { id: number; file_name: string; media_type: string; size_bytes: number; sha256: string; uploader: string; created_at: string }[] = [];
    const expenses: { id: number; date: string; category: string; description: string; reference: string; amount: string; account: string; review_status: string }[] = [{ id: 3, date: '2026-12-18', category: 'Material', description: 'Gasto aprobado de otra cuenta', reference: '', amount: '1000', account: 'supervisor', review_status: 'aprobado' }];
    let recordedProgress: string | null = null;
    await this.page.route('https://sefel.example.invalid/**', async (route) => {
      const request = route.request();
      const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision', 'X-SEFEL-Revision': '23' };
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const path = new URL(request.url()).pathname;
      let json: unknown = [];
      if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
      else if (path.endsWith('/login')) json = { token: 'test-token', account: 'terreno', expires_in: 300 };
      else if (path.endsWith('/projects/1/documents')) {
        if (request.method() === 'POST') {
          if (request.headers()['if-match'] !== '23') return route.fulfill({ status: 409, json: { detail: 'Revisión no vigente' }, headers });
          const body = request.postDataBuffer();
          if (!body?.length) return route.fulfill({ status: 422, json: { detail: 'Archivo vacío' }, headers });
          attachments.unshift({ id: 1, file_name: decodeURIComponent(request.headers()['x-sefel-filename']), media_type: 'image/png', size_bytes: body.length, sha256: 'a'.repeat(64), uploader: 'terreno', created_at: '2026-12-18T12:00:00' });
          json = { id: 1 };
        } else json = attachments;
      }
      else if (path.endsWith('/call')) {
        const { method, args } = request.postDataJSON();
        if (method === 'cost_summary' && this.failCosts) return route.fulfill({ status: 503, json: { detail: 'Servicio no disponible' }, headers });
        if (method === 'role') json = 'Jefe de Terreno';
        if (method === 'client_capabilities') json = ['project-budget-items-v1', 'financial-idempotency-v1'];
        if (method === 'projects') json = [{ id: 1, budget_id: 7, code: 'PRE-7', project_code: 'OBR-000001', project: 'Obra de prueba', client: 'Cliente de prueba', state: this.projectState, updated_at: '2026-12-18' }];
        if (method === 'project_budget_items') json = { id: 7, code: 'PRE-7', project: 'Obra de prueba', status: 'Emitido', lines: [{ line_id: 7, code: 'P-1', name: 'Excavación', unit: 'm³', quantity: { $decimal: '4.5' } }] };
        if (method === 'project_progress') json = { overall: recordedProgress === null ? null : { $decimal: recordedProgress }, lines: [{ line_id: 7, entry_id: recordedProgress === null ? null : 1, code: 'P-1', name: 'Excavación', unit: 'm³', progress: recordedProgress === null ? null : { $decimal: recordedProgress }, observation: null, created_at: null }] };
        if (method === 'add_project_progress') { recordedProgress = args[2]; json = 1; }
        if (method === 'project_log') json = entries;
        if (method === 'expenses') json = expenses;
        if (method === 'add_expense') {
          if (!request.headers()['idempotency-key']) return route.fulfill({ status: 422, json: { detail: 'Falta protección contra duplicados' }, headers });
          expenses.unshift({ id: 4, date: args[2], category: args[1], description: args[3], amount: args[4], reference: args[5], account: 'terreno', review_status: 'pendiente' });
          json = 4;
        }
        if (method === 'add_project_log_entry') {
          entries.unshift({ id: 1, project_id: 1, author: 'terreno', created_at: '2026-12-18T12:00:00', body: args[1] });
          json = 1;
        }
      }
      return route.fulfill({ json, headers });
    });
    await this.page.goto('/login');
    await this.page.getByLabel('Usuario o RUT Chileno').fill('terreno');
    await this.page.getByLabel('Contraseña', { exact: true }).fill('contraseña-de-prueba');
    await this.page.getByRole('button', { name: 'Iniciar sesión' }).click();
    await expect(this.page.getByText('Obra de prueba')).toBeVisible();
  }

  async checkProjectAccess() {
    await expect(this.page.getByRole('heading', { name: 'Proyectos & Control Financiero' })).toBeVisible();
    await this.page.getByRole('button', { name: 'Control Financiero' }).click();
    await expect(this.page.getByText('Obra de prueba').last()).toBeVisible();
    await this.page.getByRole('button', { name: 'Documentos de obra' }).click();
    const documents = this.page.getByRole('dialog', { name: 'Documentos de obra' });
    await expect(documents.getByText('No hay archivos registrados.')).toBeVisible();
    await documents.getByLabel('Tomar fotografía').setInputFiles({ name: 'foto-obra.png', mimeType: 'image/png', buffer: Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]) });
    await documents.getByRole('button', { name: 'Subir archivo' }).click();
    await expect(documents.getByText('Archivo guardado.')).toBeVisible();
    await expect(documents.getByRole('button', { name: 'foto-obra.png' })).toBeVisible();
    await documents.getByRole('button', { name: /cerrar/i }).click();
    await expect(this.page.getByRole('button', { name: 'Avance físico' })).toBeVisible();
    await expect(this.page.getByRole('button', { name: 'Bitácora' })).toBeVisible();
    await this.page.getByRole('button', { name: 'Presupuestos autorizados' }).click();
    const authorized = this.page.getByRole('region', { name: 'Presupuestos autorizados' });
    await expect(authorized.getByText('Excavación')).toBeVisible();
    await expect(authorized.getByText(/Precio|Utilidad|IVA/)).toHaveCount(0);
    await this.page.getByRole('button', { name: 'Avance físico' }).click();
    await this.page.getByRole('button', { name: 'Registrar avance de Excavación' }).click();
    await this.page.getByLabel('Avance de la partida (%)').fill('25,5');
    await this.page.getByRole('button', { name: 'Guardar avance' }).click();
    await expect(this.page.getByText('Avance registrado.', { exact: true })).toBeVisible();
    await expect(this.page.getByText('25,5 %', { exact: true })).toBeVisible();
    await this.page.getByRole('button', { name: 'Bitácora' }).click();
    await this.page.getByLabel('Nueva observación').fill('Inspección de prueba');
    await this.page.getByRole('button', { name: 'Registrar observación' }).click();
    await expect(this.page.getByText('Inspección de prueba')).toBeVisible();
    await this.page.getByRole('button', { name: /Gastos Reales/ }).click();
    await expect(this.page.getByRole('row').filter({ hasText: 'Gasto aprobado de otra cuenta' }).getByTitle('Anular gasto')).toHaveCount(0);
    await this.page.getByRole('button', { name: 'Registrar Gasto Real' }).click();
    const expense = this.page.getByRole('dialog', { name: 'Registrar gasto real' });
    await expense.getByLabel('Descripción:').fill('Material de prueba');
    await expense.getByLabel('Monto CLP:').fill('25000');
    await expense.getByRole('button', { name: 'Registrar Gasto', exact: true }).click();
    await expect(this.page.getByText('Gasto enviado para revisión.')).toBeVisible();
    await expect(this.page.getByText('Material de prueba')).toBeVisible();
    await expect(this.page.getByText('Pendiente', { exact: true })).toBeVisible();
    await expect(this.page.getByRole('row').filter({ hasText: 'Material de prueba' }).getByTitle('Anular gasto')).toBeVisible();
  }
}

test('muestra el fallo financiero y permite volver a consultar', async ({ page }) => {
  const field = new FieldManagerPage(page, true);
  await field.signInWithTestServer();
  await page.getByRole('button', { name: 'Control Financiero' }).click();
  const alert = page.getByRole('alert').filter({ hasText: 'No se pudo cargar el control de costos' });
  await expect(alert).toContainText('Servicio no disponible', { timeout: 20000 });
  field.failCosts = false;
  await alert.getByRole('button', { name: 'Reintentar' }).click();
  await expect(alert).toHaveCount(0);
  await expect(page.getByText('Planificado (Asignado) vs Gastos Reales vs Compromisos vs Saldo Disponible')).toBeVisible();
});

test('un proyecto finalizado no ofrece registrar ni anular gastos', async ({ page }) => {
  const field = new FieldManagerPage(page, false, 'Proyecto Finalizado');
  await field.signInWithTestServer();
  await page.getByRole('button', { name: 'Control Financiero' }).click();
  await expect(page.getByRole('button', { name: 'Definir Presupuesto Interno' })).toBeDisabled();
  await page.getByRole('button', { name: /Gastos Reales/ }).click();
  await expect(page.getByRole('button', { name: 'Registrar Gasto Real' })).toBeDisabled();
  await expect(page.getByRole('row').filter({ hasText: 'Gasto aprobado de otra cuenta' }).getByTitle('Anular gasto')).toHaveCount(0);
});

for (const [orientation, viewport] of [
  ['vertical', { width: 800, height: 1280 }],
  ['horizontal', { width: 1280, height: 800 }],
] as const) {
  test.describe(`Jefe de Terreno en tablet ${orientation}`, () => {
    test.use({ viewport, hasTouch: true });
    test('accede a su proyecto y a sus secciones', async ({ page }) => {
      const field = new FieldManagerPage(page);
      await field.signInWithTestServer();
      await field.checkProjectAccess();
    });
  });
}
