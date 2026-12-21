import { expect, test, type Page } from '@playwright/test';

const username = (page: Page) => page.getByLabel('Usuario o RUT Chileno');
const password = (page: Page) => page.getByLabel('Contraseña', { exact: true });
const submit = (page: Page) => page.getByRole('button', { name: 'Iniciar sesión' });

test.describe('Acceso', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('muestra el formulario', async ({ page }) => {
    await expect(username(page)).toBeVisible();
    await expect(password(page)).toBeVisible();
    await expect(submit(page)).toBeVisible();
  });

  test('solicita el usuario pendiente', async ({ page }) => {
    await password(page).fill('ensayo');
    await submit(page).click();
    await expect(page.getByText('Ingrese su nombre de usuario')).toBeVisible();
  });

  test('solicita la contraseña pendiente', async ({ page }) => {
    await username(page).fill('ensayo');
    await submit(page).click();
    await expect(page.getByText('Ingrese su contraseña')).toBeVisible();
  });

  test('permite mostrar y ocultar la contraseña', async ({ page }) => {
    await expect(password(page)).toHaveAttribute('type', 'password');
    await page.getByRole('button', { name: 'Mostrar contraseña' }).click();
    await expect(password(page)).toHaveAttribute('type', 'text');
    await page.getByRole('button', { name: 'Ocultar contraseña' }).click();
    await expect(password(page)).toHaveAttribute('type', 'password');
  });

  test('avisa cuando está activo el bloqueo de mayúsculas', async ({ page }) => {
    await password(page).dispatchEvent('keydown', { key: 'A', modifierCapsLock: true });
    await expect(page.getByText('Bloq Mayús activado').first()).toBeVisible();
  });
});

async function signIn(page: Page) {
  const resources = [
    { id: 1, code: 'R1', name: 'Perfil de acero', category: 'Material', unit: 'kg', price: '90', active: true },
    { id: 2, code: 'R2', name: 'Cemento Portland', category: 'Material', unit: 'kg', price: '80', active: true },
    { id: 3, code: 'R3', name: 'Soldador calificado', category: 'Mano de obra', unit: 'h', price: '100', active: true },
  ];
  await page.route('https://sefel.example.invalid/**', async route => {
    const request = route.request();
    const headers = {
      'access-control-allow-origin': '*', 'access-control-allow-headers': '*',
      'access-control-allow-methods': 'GET, POST, OPTIONS', 'X-SEFEL-Revision': '7',
      'access-control-expose-headers': 'X-SEFEL-Revision',
    };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json: unknown = [];
    if (path.endsWith('/health')) json = { service: 'SEFEL', version: '2.0.0' };
    if (path.endsWith('/login')) json = { token: 'test-token', account: 'ensayo', expires_in: 300 };
    if (path.endsWith('/call')) {
      const { method, args } = request.postDataJSON() as { method: string; args: string[] };
      if (method === 'role') json = 'Administrador principal';
      if (method === 'active_project_financials') {
        json = { active_projects: 0, has_recorded_expenses: false, planned: '0', actual: '0', committed: '0', balance: '0', available: '0' };
      }
      if (method === 'resources') {
        const [search = '', category = 'Todas'] = args;
        json = resources.filter(row => (!category || category === 'Todas' || row.category === category)
          && (row.code + ' ' + row.name).toLowerCase().includes(search.toLowerCase()));
      }
    }
    return route.fulfill({ headers, json });
  });
  await page.goto('/login');
  await username(page).fill('ensayo');
  await password(page).fill('contraseña-de-prueba');
  await submit(page).click();
  await expect(page.getByRole('heading', { name: 'Control de obras' })).toBeVisible({ timeout: 20000 });
}

test.describe('Panel de control', () => {
  test.beforeEach(async ({ page }) => { await signIn(page); });

  test('muestra los importes de presupuestos y proyectos', async ({ page }) => {
    await expect(page.getByText('En elaboración', { exact: true })).toBeVisible();
    await expect(page.getByText('Saldo disponible', { exact: true })).toBeVisible();
  });

  for (const [name, path] of [['Recursos', '/resources'], ['Proyectos', '/projects']]) {
    test('navega a ' + name, async ({ page }) => {
      await page.getByRole('link', { name, exact: true }).click();
      await expect(page).toHaveURL(new RegExp(path + '$'));
    });
  }

  test('expande y colapsa el menú', async ({ page }) => {
    const collapse = page.getByRole('button', { name: 'Colapsar menú' });
    const expand = page.getByRole('button', { name: 'Expandir menú' });
    await expand.click();
    await expect(collapse).toHaveAttribute('aria-expanded', 'true');
    await collapse.click();
    await expect(expand).toHaveAttribute('aria-expanded', 'false');
  });
});

test.describe('Recursos', () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page);
    await page.getByRole('link', { name: 'Recursos', exact: true }).click();
    await expect(page.getByText('Perfil de acero')).toBeVisible();
  });

  test('muestra la tabla con código y nombre', async ({ page }) => {
    const table = page.getByRole('table');
    await expect(table.getByRole('columnheader', { name: 'Código' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Nombre del Insumo' })).toBeVisible();
  });

  test('busca por texto en todas las categorías', async ({ page }) => {
    await page.getByPlaceholder('Buscar por código o nombre de recurso...').fill('acero');
    await expect(page.getByText('Cemento Portland')).not.toBeVisible();
    await expect(page.getByText('Perfil de acero')).toBeVisible();
  });

  test('filtra por categoría', async ({ page }) => {
    await page.getByRole('combobox').click();
    await page.getByRole('option', { name: 'Materiales', exact: true }).click();
    await expect(page.getByText('Soldador calificado')).not.toBeVisible();
    await expect(page.getByText('Perfil de acero')).toBeVisible();
  });
});
