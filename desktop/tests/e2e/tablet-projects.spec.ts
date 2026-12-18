import { expect, test, type Page } from '@playwright/test';

class FieldManagerPage {
  constructor(private readonly page: Page) {}

  async signInWithTestServer() {
    const entries: { id: number; project_id: number; author: string; created_at: string; body: string }[] = [];
    await this.page.route('https://sefel.example.invalid/**', async (route) => {
      const request = route.request();
      const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-expose-headers': 'X-SEFEL-Revision', 'X-SEFEL-Revision': 'rev-prueba' };
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const path = new URL(request.url()).pathname;
      let json: unknown = [];
      if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
      else if (path.endsWith('/login')) json = { token: 'test-token', account: 'terreno', expires_in: 300 };
      else if (path.endsWith('/call')) {
        const { method, args } = request.postDataJSON();
        if (method === 'role') json = 'Jefe de Terreno';
        if (method === 'projects') json = [{ id: 1, budget_id: null, code: '', project_code: 'OBR-000001', project: 'Obra de prueba', client: 'Cliente de prueba', state: 'Sin presupuesto', updated_at: '2026-12-18' }];
        if (method === 'project_progress') json = { overall: null, lines: [] };
        if (method === 'project_log') json = entries;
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
    await expect(this.page.getByRole('button', { name: 'Avance físico' })).toBeVisible();
    await expect(this.page.getByRole('button', { name: 'Bitácora' })).toBeVisible();
    await this.page.getByRole('button', { name: 'Avance físico' }).click();
    await expect(this.page.getByText('El proyecto no tiene partidas.')).toBeVisible();
    await this.page.getByRole('button', { name: 'Bitácora' }).click();
    await this.page.getByLabel('Nueva observación').fill('Inspección de prueba');
    await this.page.getByRole('button', { name: 'Registrar observación' }).click();
    await expect(this.page.getByText('Inspección de prueba')).toBeVisible();
  }
}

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
