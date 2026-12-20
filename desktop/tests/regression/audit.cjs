const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const origin = 'http://127.0.0.1:5175';
const money = (value) => ({ $decimal: value });
const fixture = { id: 1, code: 'REC-000001', name: 'Acero “Ñuble”, prueba', category: 'Material', unit: 'kg', price: money('0.49'), active: true };

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-background-networking', '--disable-gpu', '--disable-crash-reporter'] });
  let failed = 0;
  async function run(name, test, config = {}) {
    const context = await browser.newContext({ acceptDownloads: true, viewport: config.viewport, deviceScaleFactor: config.scale });
    const calls = [];
    const requests = [];
    let expired = false;
    await context.route('**/*', async (route) => {
      const url = new URL(route.request().url());
      if (url.origin === origin) {
        const asset = url.pathname.includes('.') ? url.pathname.slice(1) : 'index.html';
        return route.fulfill({ path: path.join(__dirname, '../../dist', asset) }).catch(() => route.abort());
      }
      const endpoint = url.pathname;
      let body = null; try { body = route.request().postDataJSON(); } catch { /* import files are raw bytes */ }
      const method = body?.method || endpoint;
      calls.push(method);
      if (method === 'add_expense') requests.push(route.request().headers()['idempotency-key']);
      const replies = { role: config.role || 'Cargo Mayor', resources: [fixture], company: {}, allowed: true, client_capabilities: ['financial-idempotency-v1'], save_budget: 1, ...(config.replies || {}) };
      if (endpoint.endsWith('/health')) return route.fulfill({ json: { service: 'SEFEL', version: config.healthVersion || '1.8.0-rc5' } });
      if (endpoint === '/v1/login') return route.fulfill({ json: { token: 'token-ficticio-auditoria', account: 'auditoria', expires_in: 1800 } });
      if (config.uncertainWrite === method) return route.fulfill({ status: config.uncertainStatus || 500, json: { detail: 'Fallo de ensayo después de enviar' } });
      if (config.unavailableMethod === method) return route.fulfill({ status: 404, json: { detail: 'Operación no disponible' } });
      if (expired && method === 'resources') {
        return route.fulfill({ status: 401, json: { detail: 'Sesión vencida, simulada' } });
      }
      if (endpoint === '/v1/call') return route.fulfill({ json: replies[method] ?? [], headers: config.rpcHeaders });
      if (endpoint === '/v1/password-reset') return route.fulfill({ json: { reset: true } });
      if (/^\/v1\/projects\/\d+\/documents$/.test(endpoint)) return route.fulfill({ json: route.request().method() === 'POST' ? {id:1} : [], headers:{'X-SEFEL-Revision':'1','Access-Control-Expose-Headers':'X-SEFEL-Revision'} });
      if (endpoint.startsWith('/v1/catalog/import/') && replies[method]) return route.fulfill({ json: replies[method], headers: { 'X-SEFEL-Revision': '1', 'Access-Control-Expose-Headers': 'X-SEFEL-Revision' } });
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    try {
      await page.goto(origin + '/login');
      if (!config.noLogin) {
        await page.locator('#username').fill('auditoria');
        await page.locator('#password').fill('solo-fixture');
        await page.locator('#password').press('Enter');
        await page.waitForURL(config.role === 'Administrador' ? '**/admin' : config.role === 'Jefe de Terreno' ? '**/projects' : '**/dashboard');
      }
      await test(page, calls, () => { expired = true; }, requests);
      console.log('OBSERVADO ' + name);
    } catch (error) {
      failed++;
      console.error('INCONCLUSO ' + name + '\n' + error.message);
    } finally {
      await context.close();
    }
  }
  await run('Ayuda conserva fondo opaco y foco en ambos temas', async (page) => {
    const trigger = page.getByRole('button', { name: 'Ayuda de esta pantalla' });
    for (const dark of [false, true]) {
      await page.evaluate((enabled) => document.documentElement.classList.toggle('dark', enabled), dark);
      await trigger.click();
      const dialog = page.getByRole('dialog', { name: 'Ayuda · Vista general' });
      await dialog.waitFor({ state: 'visible' });
      const background = await dialog.evaluate((element) => getComputedStyle(element).backgroundColor);
      assert.match(background, /^rgb\(/, `El fondo de ayuda debe ser opaco: ${background}`);
      await page.keyboard.press('Escape');
      await dialog.waitFor({ state: 'hidden' });
      await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === 'Ayuda de esta pantalla');
      assert(await trigger.evaluate((element) => document.activeElement === element), 'El foco no volvió a ayuda');
    }
  });
  await run('Dashboard actualiza el resumen alternativo y detiene consultas al salir', async (page, calls) => {
    await page.waitForFunction(() => document.body.textContent.includes('Control de obras'));
    await page.waitForTimeout(1000);
    const before = calls.filter(x => x === 'cost_summary').length;
    assert(before >= 1, 'No se consultó el resumen alternativo');
    await page.waitForTimeout(6000);
    assert(calls.filter(x => x === 'cost_summary').length > before, 'No se actualizó el resumen alternativo');
    await page.locator('nav a[href="/resources"]').click();
    const afterClose = calls.filter(x => x === 'cost_summary').length;
    await page.waitForTimeout(6000);
    assert.equal(calls.filter(x => x === 'cost_summary').length, afterClose);
  }, { unavailableMethod: 'active_project_financials', replies: {
    projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: '', state: 'Proyecto en Ejecución' }],
    cost_summary: [{ category: 'Material', planned: money('100'), actual: money('10'), committed: money('5'), balance: money('90'), available: money('85') }],
  } });
  await run('Búsqueda global abre el recurso y filtra el catálogo', async (page, calls) => {
    await page.getByRole('button', { name: 'Buscar en SEFEL' }).waitFor();
    await page.keyboard.press('Control+k');
    const dialog = page.getByRole('dialog', { name: 'Buscar en SEFEL' });
    await dialog.getByLabel('Buscar por nombre o código').fill('Acero');
    await dialog.getByRole('button', { name: /Recurso.*Acero/ }).click();
    await page.waitForURL('**/resources');
    await page.waitForFunction(() => document.querySelector('input[placeholder="Buscar por código o nombre de recurso..."]')?.value === 'REC-000001');
    assert.equal(await page.getByPlaceholder('Buscar por código o nombre de recurso...').inputValue(), 'REC-000001');
    assert(calls.includes('global_search'));
  }, { replies: { global_search: [{ kind: 'resource', id: 1, code: 'REC-000001', name: 'Acero “Ñuble”, prueba' }] } });
  await run('Búsqueda desde recursos restablece filtro previo', async (page) => {
    await page.locator('nav a[href="/resources"]').click();
    await page.getByRole('combobox').first().click();
    await page.getByRole('option', { name: 'Equipos y Maquinaria' }).click();
    await page.getByRole('button', { name: 'Buscar en SEFEL' }).click();
    const dialog = page.getByRole('dialog', { name: 'Buscar en SEFEL' });
    await dialog.getByLabel('Buscar por nombre o código').fill('Acero');
    await dialog.getByRole('button', { name: /Recurso.*Acero/ }).click();
    await page.waitForFunction(() => document.querySelector('input[placeholder="Buscar por código o nombre de recurso..."]')?.value === 'REC-000001');
    await page.getByRole('combobox').first().getByText('Todas las categorías').waitFor();
  }, { replies: { global_search: [{ kind: 'resource', id: 1, code: 'REC-000001', name: 'Acero “Ñuble”, prueba' }] } });
  await run('Borrador sin cliente enviado a save_budget', async (page, calls) => {
    await page.locator('nav a[href="/budgets"]').click();
    await page.getByRole('button', { name: 'Nuevo Presupuesto' }).click();
    const dialog = page.getByRole('dialog', { name: 'Nuevo Presupuesto' });
    await dialog.locator('#budget-project').fill('Obra ficticia Ñuble');
    await dialog.locator('#budget-date').fill('2026-12-03');
    const [response] = await Promise.all([
      page.waitForResponse(response => response.request().postDataJSON()?.method === 'save_budget'),
      dialog.getByRole('button', { name: 'Crear Presupuesto', exact: true }).click(),
    ]);
    assert.equal(response.status(), 200);
    assert.deepEqual(response.request().postDataJSON().args, ['', '2026-12-03', 'Obra ficticia Ñuble', '']);
    assert(calls.includes('save_budget'));
  });
  await run('Presupuestos mantiene el foco y permite cerrar sin guardar', async (page, calls) => {
    await page.locator('nav a[href="/budgets"]').click();
    const opener = page.getByRole('button', { name: 'Nuevo Presupuesto', exact: true });
    await opener.click();
    const dialog = page.getByRole('dialog', { name: 'Nuevo Presupuesto' });
    await dialog.waitFor();
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press('Tab');
      assert(await dialog.evaluate(node => node.contains(document.activeElement)));
    }
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    await page.waitForFunction(() => document.activeElement?.textContent?.trim() === 'Nuevo Presupuesto');
    assert(!calls.includes('save_budget'));
  });
  await run('El diálogo permanece centrado y visible con y sin movimiento', async (page) => {
    await page.locator('nav a[href="/budgets"]').click();
    for (const reducedMotion of ['no-preference', 'reduce']) {
      await page.emulateMedia({ reducedMotion });
      await page.getByRole('button', { name: 'Nuevo Presupuesto', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Nuevo Presupuesto' });
      await dialog.waitFor();
      await page.waitForTimeout(300);
      const box = await dialog.boundingBox();
      const viewport = await page.evaluate(() => ({ width: document.documentElement.clientWidth, height: document.documentElement.clientHeight }));
      assert(box && viewport);
      assert(Math.abs(box.x + box.width / 2 - viewport.width / 2) <= 8, JSON.stringify({ box, viewport, reducedMotion }));
      assert(Math.abs(box.y + box.height / 2 - viewport.height / 2) <= 8, JSON.stringify({ box, viewport, reducedMotion }));
      assert(box.x >= 0 && box.y >= 0 && box.x + box.width <= viewport.width && box.y + box.height <= viewport.height);
      await page.keyboard.press('Escape');
      await dialog.waitFor({ state: 'hidden' });
    }
  }, { viewport: { width: 820, height: 520 } });
  await run('Token en memoria y cierre de interfaz tras 401', async (page, calls, expire) => {
    assert.equal(await page.evaluate(() => localStorage.getItem('sefel_token')), null);
    await page.clock.install({ time: new Date(Date.now() + 301000) });
    expire();
    await Promise.all([page.waitForResponse(response => response.status() === 401 && response.request().postDataJSON()?.method === 'resources'), page.locator('nav a[href="/resources"]').click()]);
    await page.locator('#username').waitFor();
    assert.equal(await page.evaluate(() => localStorage.getItem('sefel_token')), null);
  });
  await run('Terreno consulta APU en solo lectura y no puede abrir Reportes comerciales', async (page) => {
    await page.locator('nav a[href="/apu"]').click();
    await page.waitForURL('**/apu');
    assert(await page.getByRole('button', { name: /Nuevo APU/i }).isDisabled());
    assert.equal(await page.locator('nav a[href="/reports"]').count(), 0);
    await page.evaluate(() => {
      window.history.pushState({}, '', '/reports');
      window.dispatchEvent(new PopStateEvent('popstate'));
    });
    await page.waitForURL('**/projects');
  }, { role: 'Jefe de Terreno' });
  await run('Recursos mantiene el foco en el formulario y lo devuelve al cerrar con Escape', async (page, calls) => {
    await page.locator('nav a[href="/resources"]').click();
    const opener = page.getByRole('button', { name: 'Nuevo Recurso', exact: true });
    await opener.click();
    const dialog = page.getByRole('dialog', { name: 'Nuevo Recurso / Insumo' });
    await dialog.waitFor();
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press('Tab');
      assert(await dialog.evaluate((node) => node.contains(document.activeElement)));
    }
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    await page.waitForFunction(() => document.activeElement?.textContent?.trim() === 'Nuevo Recurso');
    assert(!calls.includes('save_resource'));
  });
  await run('Administración emite un código y el trabajador puede canjearlo', async (page, calls) => {
    await page.getByRole('button', { name: 'Restablecer contraseña' }).click();
    await page.locator('#reset-code').fill('a'.repeat(43));
    await page.locator('#reset-password').fill('contraseña-sintética-123');
    await page.locator('#reset-confirm').fill('contraseña-sintética-123');
    await page.getByRole('button', { name: 'Restablecer contraseña', exact: true }).click();
    await page.getByText('Contraseña actualizada. Ya puede iniciar sesión.').waitFor();
    assert(calls.includes('/v1/password-reset'));
  }, { noLogin: true });
  await run('Administración genera el código privado de un trabajador activo', async (page, calls) => {
    await page.getByRole('button', { name: 'Restablecer contraseña' }).click();
    const dialog = page.getByRole('dialog', { name: 'Código de restablecimiento' });
    await dialog.getByLabel('Código de restablecimiento').waitFor();
    assert(calls.includes('issue_password_reset'));
    await page.keyboard.press('Escape');
    await dialog.waitFor({state:'hidden'});
  }, { role: 'Administrador', replies: { worker_records: [{id:1,rut:'12345678-5',state:'active',first_name:'Persona',last_name:'Sintética',email:'persona@example.test',account:'trabajador',role:'Cargo Mayor'}], issue_password_reset:{code:'a'.repeat(43),expires_at:9999999999} } });
  await run('Administración retiene el foco y cancela los formularios con Escape', async (page, calls) => {
    for (const [openerName, title, field] of [
      ['Registrar Trabajador', 'Registrar trabajador o cuenta', '#new-user-name'],
      ['Bloquear IP Manualmente', 'Bloquear dirección IP', '#block-ip-address'],
    ]) {
      if (field === '#new-user-name') {
        await page.getByRole('button', { name: /Cuentas y bloqueos/i }).click();
      } else {
        await page.getByRole('button', { name: /Protección de red/i }).click();
      }
      const opener = page.getByRole('button', { name: openerName, exact: true });
      await opener.click();
      const dialog = page.getByRole('dialog', { name: title });
      await dialog.locator(field).waitFor();
      for (let i = 0; i < 8; i++) {
        await page.keyboard.press('Tab');
        assert(await dialog.evaluate(node => node.contains(document.activeElement)));
      }
      await page.keyboard.press('Escape');
      await dialog.waitFor({ state: 'hidden' });
      await page.waitForFunction(button => button === document.activeElement, await opener.elementHandle());
    }
    assert(!calls.includes('create_account'));
    assert(!calls.includes('block_ip'));
  }, { role: 'Administrador', replies: { has_installation_owner: false } });
  await run('Monitoreo administrativo muestra métricas reales y estados ausentes', async (page, calls) => {
    assert(!calls.includes('system_metrics'));
    await page.getByRole('button', { name: 'Monitoreo', exact: true }).click();
    const panel = page.getByRole('region', { name: 'Estado operativo' });
    await panel.getByText('Solicitudes pendientes', { exact: true }).waitFor();
    assert.equal(await panel.getByText('7', { exact: true }).count(), 1);
    assert.equal(await panel.getByText('No disponible', { exact: true }).count(), 2);
    assert.equal(await panel.getByText(/presupuesto|proyectos/i).count(), 0);
    const before = calls.filter(x => x === 'system_metrics').length;
    await page.waitForTimeout(6000);
    assert(calls.filter(x => x === 'system_metrics').length > before, 'Las métricas no se actualizaron');
    await page.getByRole('button', { name: 'Solicitudes y trabajadores', exact: true }).click();
    const afterClose = calls.filter(x => x === 'system_metrics').length;
    await page.waitForTimeout(6000);
    assert.equal(calls.filter(x => x === 'system_metrics').length, afterClose);
  }, { role: 'Administrador', replies: { system_metrics: {
    service: { status: 'available', version: '1.8.0-rc5', engine: 'mariadb' },
    database: { status: 'available', users: 4, locked_accounts: 0, pending_workers: 7, audit_revision: 18 },
    sessions: { status: 'available', active_sessions: 2, blocked_ips: 1 },
    backup: { status: 'unavailable' },
    host_resources: { status: 'unavailable' },
  } } });
  await run('Monitoreo no presenta la presencia de checksum como recuperación verificada', async (page) => {
    await page.getByRole('button', { name: 'Monitoreo', exact: true }).click();
    const panel = page.getByRole('region', { name: 'Estado operativo' });
    await panel.getByText('Archivo de checksum', { exact: true }).waitFor();
    assert.equal(await panel.getByText(/no verifica su integridad, el alcance del respaldo/i).count(), 1);
  }, { role: 'Administrador', replies: { system_metrics: {
    service: { status: 'available', version: '1.8.0-rc5', engine: 'mariadb' },
    database: { status: 'available', users: 4, locked_accounts: 0, pending_workers: 0, audit_revision: 18 },
    sessions: { status: 'available', active_sessions: 2, blocked_ips: 0 },
    backup: { status: 'available', modified_epoch: 1700000000, sha256_present: true },
    host_resources: { status: 'unavailable' },
  } } });
  await run('Proyectos mantiene y devuelve el foco al cancelar un gasto', async (page, calls) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: /Gastos Reales/i }).click();
    const opener = page.getByRole('button', { name: 'Registrar Gasto Real' });
    await opener.click();
    const dialog = page.getByRole('dialog', { name: 'Registrar gasto real' });
    await dialog.waitFor();
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press('Tab');
      assert(await dialog.evaluate(node => node.contains(document.activeElement)));
    }
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    await page.waitForFunction(button => button === document.activeElement, await opener.elementHandle());
    assert(!calls.includes('add_expense'));
  }, { replies: { projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }] } });
  await run('Los gastos pendientes se revisan con motivo y no se presentan como activos', async (page, calls) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: /Gastos Reales/i }).click();
    await page.getByText('Pendiente', { exact: true }).waitFor();
    await page.getByRole('button', { name: 'Rechazar', exact: true }).click();
    await page.getByLabel(/Motivo/).fill('Comprobante incompleto');
    await page.getByRole('button', { name: 'Confirmar revisión' }).click();
    await page.getByText('Gasto rechazado.', { exact: true }).waitFor();
    assert(calls.includes('review_expense'));
  }, { replies: {
    projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }],
    expenses: [{ id: 7, project_id: 1, category: 'Material', date: '2026-12-01', description: 'Compra', reference: '', amount: money('15.23'), account: 'terreno', void_reason: null, review_status: 'pendiente' }],
    review_expense: { id: 7, review_status: 'rechazado' },
  } });
  await run('Avance físico registra una partida y conserva su revisión', async (page, calls) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: 'Avance físico', exact: true }).click();
    await page.getByText('Sin información suficiente').waitFor();
    await page.getByRole('button', { name: 'Registrar avance de Excavación' }).click();
    await page.getByLabel('Avance de la partida (%)').fill('35,5');
    await page.getByLabel('Observación opcional').fill('Avance revisado');
    const [response] = await Promise.all([
      page.waitForResponse(response => response.request().postDataJSON()?.method === 'add_project_progress'),
      page.getByRole('button', { name: 'Guardar avance' }).click(),
    ]);
    assert.equal(response.status(), 200);
    assert.deepEqual(response.request().postDataJSON().args, [1, 7, '35.5', 'Avance revisado']);
    assert.equal(response.request().headers()['if-match'], '42');
    assert(calls.includes('project_progress'));
  }, { rpcHeaders: { 'X-SEFEL-Revision': '42', 'Access-Control-Expose-Headers': 'X-SEFEL-Revision' }, replies: {
    projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }],
    project_progress: { overall: null, lines: [{ line_id: 7, entry_id: null, code: 'P-1', name: 'Excavación', unit: 'm³', progress: null, observation: null, created_at: null }] },
    add_project_progress: 9,
  } });
  await run('Importar recursos exige vista previa y confirma el lote revisado', async (page, calls) => {
    await page.locator('nav a[href="/resources"]').click();
    await page.getByRole('button', { name: 'Importar catálogo' }).click();
    await page.locator('#catalog-file').setInputFiles({ name: 'recursos.csv', mimeType: 'text/csv', buffer: Buffer.from('nombre;categoría;unidad;precio\nArena;Material;m3;123\n') });
    await page.getByRole('button', { name: 'Revisar archivo' }).click();
    await page.getByText('1 registros o grupos revisados; 0 errores.').waitFor();
    await page.getByRole('button', { name: 'Confirmar importación' }).click();
    await page.getByText('Importación terminada: 1 registros creados.').waitFor();
    assert(calls.includes('/v1/catalog/import/recursos/csv/confirm'));
  }, { replies: {
    '/v1/catalog/import/recursos/csv/preview': { rows: [{ row: 2 }], errors: [], sha256: 'a'.repeat(64) },
    '/v1/catalog/import/recursos/csv/confirm': { created: [{ id: 5 }], errors: [] },
  } });
  await run('Un gasto incierto bloquea reintentos tras reabrir hasta revisar movimientos', async (page, calls) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: /Gastos Reales/i }).click();
    const opener = page.getByRole('button', { name: 'Registrar Gasto Real' });
    await opener.click();
    let dialog = page.getByRole('dialog', { name: 'Registrar gasto real' });
    await dialog.locator('#expense-desc').fill('Material de ensayo');
    await dialog.locator('#expense-val').fill('1000');
    await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).click();
    await dialog.getByRole('alert').waitFor();
    assert.match(await dialog.getByRole('alert').innerText(), /No se pudo confirmar/);
    assert(await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).isDisabled());
    await dialog.getByRole('button', { name: 'Cancelar' }).click();
    await opener.click();
    dialog = page.getByRole('dialog', { name: 'Registrar gasto real' });
    assert(await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).isDisabled());
    await page.reload();
    await page.locator('#username').fill('auditoria');
    await page.locator('#password').fill('solo-fixture');
    await page.locator('#password').press('Enter');
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: /Gastos Reales/i }).click();
    await page.getByRole('button', { name: 'Registrar Gasto Real' }).click();
    dialog = page.getByRole('dialog', { name: 'Registrar gasto real' });
    assert(await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).isDisabled());
    await dialog.getByRole('button', { name: 'Consultar movimientos' }).click();
    await dialog.getByText('No hay movimientos visibles.').waitFor();
    await dialog.getByRole('button', { name: 'Ya revisé los movimientos' }).click();
    assert(await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).isEnabled());
    assert.equal(calls.filter(x => x === 'add_expense').length, 1);
  }, { uncertainWrite: 'add_expense', uncertainStatus: 425, replies: { projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }], expenses: [] } });
  await run('Un reintento financiero usa la misma clave sin habilitar edición', async (page, calls, _expire, requests) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: /Gastos Reales/i }).click();
    await page.getByRole('button', { name: 'Registrar Gasto Real' }).click();
    const dialog = page.getByRole('dialog', { name: 'Registrar gasto real' });
    await dialog.locator('#expense-desc').fill('Compra sintética');
    await dialog.locator('#expense-val').fill('100');
    await dialog.getByRole('button', { name: 'Registrar Gasto', exact: true }).click();
    await dialog.getByRole('button', { name: 'Verificar la misma operación' }).waitFor();
    assert(await dialog.locator('#expense-desc').isDisabled());
    await dialog.getByRole('button', { name: 'Verificar la misma operación' }).click();
    await page.waitForTimeout(300);
    assert.equal(calls.filter(x => x === 'add_expense').length, 2);
    assert(requests[0] && requests[0] === requests[1]);
  }, { uncertainWrite: 'add_expense', uncertainStatus: 425, replies: { projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }], expenses: [] } });
  await run('Bitácora solicita revisión ante resultado incierto', async (page) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: 'Bitácora' }).click();
    await page.getByText('Avance registrado').waitFor();
    await page.locator('#project-log-text').fill('Nueva observación');
    await page.getByRole('button', { name:'Registrar observación' }).click();
    await page.getByText(/No se pudo confirmar el registro/).waitFor();
    assert(await page.locator('#project-log-text').isDisabled());
    await page.getByRole('button', { name:'Actualizar bitácora' }).click();
    await page.getByText(/Revisa si la observación/).waitFor();
    await page.getByRole('button', { name:'Ya revisé la lista' }).click();
    assert(await page.locator('#project-log-text').isEnabled());
  }, { uncertainWrite: 'add_project_log_entry', rpcHeaders: {'X-SEFEL-Revision':'1','Access-Control-Expose-Headers':'X-SEFEL-Revision'}, replies: { project_log:[{id:1,project_id:1,author:'Personal autorizado',created_at:'2026-12-12T12:00:00Z',body:'Avance registrado'}], projects:[{id:1,budget_id:2,project:'Obra ficticia',client:'Cliente ficticio',state:'Proyecto en Ejecución'}] } });
  await run('Proyectos permite cargar documentos en la obra autorizada', async (page, calls) => {
    await page.locator('nav a[href="/projects"]').click();
    await page.getByRole('button', { name: 'Control Financiero' }).click();
    await page.getByRole('button', { name: 'Documentos de obra' }).click();
    const dialog = page.getByRole('dialog', { name: 'Documentos de obra' });
    await dialog.getByLabel('Seleccionar archivo').setInputFiles({ name:'archivo.pdf', mimeType:'application/pdf', buffer:Buffer.from('%PDF-sintetico') });
    await dialog.getByRole('button', { name:'Subir archivo' }).click();
    await dialog.getByText('Archivo guardado.').waitFor();
    assert(calls.includes('/v1/projects/1/documents'));
  }, { replies: { projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }] } });
  await run('Ofertas muestran impacto antes de aplicar el precio', async (page, calls) => {
    await page.locator('nav a[href="/resources"]').click();
    await page.getByRole('button', { name:'Ofertas', exact:true }).first().click();
    const dialog = page.getByRole('dialog', { name:/Ofertas de/ });
    await dialog.getByText('Proveedor sintético', { exact:false }).first().waitFor();
    await dialog.getByText('Condiciones: Entrega en cinco días').waitFor();
    await dialog.getByRole('button', { name:'Revisar impacto' }).click();
    await dialog.getByText('Confirmar selección').waitFor();
    assert(!calls.includes('apply_supplier_offer'));
    await dialog.getByRole('button', { name:'Aplicar precio al catálogo' }).click();
    await dialog.getByText('Precio actualizado y registrado en el historial.').waitFor();
    assert(calls.includes('apply_supplier_offer'));
  }, { rpcHeaders: {'X-SEFEL-Revision':'1','Access-Control-Expose-Headers':'X-SEFEL-Revision'}, replies: { supplier_offers:[{id:1,supplier_name:'Proveedor sintético',sku:'SKU',source:'Fuente',observed_on:'2026-12-12',published_price:'120',currency:'CLP',package_quantity:'1',package_unit:'kg',price_basis:'neto',status:'disponible',normalized_price:'120',target_unit:'kg',catalog_price:'120',terms:'Entrega en cinco días'}], supplier_offer_impact:{current_master_price:money('100'),candidate_unit_price:money('120'),delta:money('20'),affected_apus:[],affected_draft_budgets:[],issued_budgets_modified:0}, resource_price_changes:[],apply_supplier_offer:1 } });
  await run('Historial de revisiones muestra el origen de cada documento', async (page) => {
    await page.locator('nav a[href="/budgets"]').click();
    await page.getByRole('button', { name:'Abrir' }).first().click();
    await page.getByRole('button', { name:'Historial de revisiones' }).click();
    const dialog = page.getByRole('dialog', { name:'Historial de revisiones' });
    await dialog.getByText('Origen: PRE-1').waitFor();
    assert(await dialog.getByRole('button', { name:'PRE-2' }).isVisible());
  }, { replies: { budget_summaries:[{id:1,code:'PRE-1',project:'Obra sintética',client:'Cliente sintético',date:'2026-12-01',status:'Emitido',total:money('100')}], budget:{id:1,code:'PRE-1',project:'Obra sintética',client:'Cliente sintético',date:'2026-12-01',status:'Emitido'}, lines:[], total:money('100'), budget_revision_history:[{id:1,code:'PRE-1',date:'2026-12-01',status:'Emitido',parent_id:null},{id:2,code:'PRE-2',date:'2026-12-02',status:'En elaboración',parent_id:1}] } });
  await run('Recursos consulta y registra referencias sin alterar el precio maestro', async (page, calls) => {
    await page.locator('nav a[href="/resources"]').click();
    await page.getByRole('button', { name: /Referencias de Acero/ }).click();
    const dialog = page.getByRole('dialog', { name: /Referencias de Acero/ });
    await dialog.getByText(/SKU 456/).waitFor();
    await dialog.getByRole('button', { name: 'Registrar referencia' }).click();
    for (const [name, value] of [['Fuente','Proveedor'], ['Identificador del producto','123'], ['SKU','456'], ['URL de Sodimac','https://www.sodimac.cl/producto'], ['Cantidad de presentación','25'], ['Unidad de presentación','kg'], ['Precio CLP','2590']]) await dialog.getByLabel(name, { exact: true }).fill(value);
    await dialog.getByRole('button', { name: 'Guardar referencia' }).click();
    await dialog.getByText('Referencia registrada.').waitFor();
    assert(calls.includes('record_price_reference'));
    assert(!calls.includes('save_resource'));
  }, { replies: { revision: 42, record_price_reference: { id: 5 }, price_references: [{ id: 5, resource_id: 1, source: 'Proveedor', product_id: '123', sku_id: '456', url: 'https://www.sodimac.cl/producto', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2590, normalized_unit_price: '103.6000', observed_at: '2026-12-13' }] } });
  await run('Proyectos conserva importes legibles en ambos temas', async (page) => {
    await page.locator('nav a[href="/projects"]').click();
    const opener = page.getByRole('button', { name: 'Control Financiero' });
    await opener.click();
    const panel = page.getByRole('dialog', { name: 'Obra ficticia' });
    const close = panel.getByRole('button', { name: 'Cerrar control financiero' });
    assert(await close.evaluate(node => node === document.activeElement));
    const row = page.getByRole('row').filter({ hasText: 'Material' });
    const amount = row.getByRole('cell').last();
    await amount.waitFor();
    assert.match(await amount.innerText(), /999/);
    assert.equal(await amount.evaluate(node => getComputedStyle(node).whiteSpace), 'nowrap');
    const colors = await row.getByRole('cell').first().evaluate(node => {
      const root = document.documentElement;
      const previous = root.classList.contains('dark');
      const colorFor = dark => {
        root.classList.toggle('dark', dark);
        return getComputedStyle(node).color;
      };
      try {
        return [colorFor(false), colorFor(true)];
      } finally {
        root.classList.toggle('dark', previous);
      }
    });
    assert.notEqual(...colors);
    await page.keyboard.press('Escape');
    await panel.waitFor({ state: 'hidden' });
    assert(await opener.evaluate(node => node === document.activeElement));
  }, { viewport: { width: 900, height: 620 }, replies: {
    projects: [{ id: 1, budget_id: 2, project: 'Obra ficticia', client: 'Cliente ficticio', state: 'Proyecto en Ejecución' }],
    cost_summary: [{
      category: 'Material', planned: money('999999999.99'), actual: money('0'),
      balance: money('999999999.99'), committed: money('0'), available: money('999999999.99'),
    }],
  } });
  await run('Administrador revoca una sesión con la revisión de la lista', async (page, calls) => {
    await page.getByRole('button', { name: 'Sesiones', exact: true }).click();
    await page.getByText('cuenta-sintetica', { exact: true }).waitFor();
    assert(!calls.includes('session_policy'));
    assert.equal(await page.getByRole('button', { name: 'Guardar inactividad' }).count(), 0);
    await page.getByRole('button', { name: 'Revocar sesión', exact: true }).click();
    await page.getByRole('button', { name: 'Cancelar revocación' }).click();
    assert(!calls.includes('revoke_session'));
    await page.getByRole('button', { name: 'Revocar sesión', exact: true }).click();
    const [reply] = await Promise.all([
      page.waitForResponse(response => response.request().postDataJSON()?.method === 'revoke_session'),
      page.getByRole('button', { name: 'Confirmar revocación' }).click(),
    ]);
    assert.equal(reply.status(), 200);
    assert.deepEqual(reply.request().postDataJSON().args, ['0123456789ab']);
    assert.equal(reply.request().headers()['if-match'], '43');
    assert.equal(reply.request().headers()['x-sefel-user-activity'], '1');
  }, { role: 'Administrador', rpcHeaders: { 'X-SEFEL-Revision': '43', 'Access-Control-Expose-Headers': 'X-SEFEL-Revision' }, replies: {
    active_sessions: [{ session_id: '0123456789ab', account: 'cuenta-sintetica', last_activity: 1796325363, device: 'Windows' }],
    revoke_session: true,
  } });
  await run('Propietario actualiza la inactividad dentro del rango del servidor', async (page, calls) => {
    await page.locator('nav a[href="/admin"]').click();
    await page.getByRole('button', { name: 'Sesiones', exact: true }).click();
    const idle = page.getByRole('spinbutton', { name: 'Inactividad en segundos' });
    await idle.waitFor();
    assert.equal(await idle.inputValue(), '900');
    const save = page.getByRole('button', { name: 'Guardar inactividad' });
    await idle.fill('299');
    await save.click();
    assert.equal(await idle.evaluate(input => input.validity.rangeUnderflow), true);
    assert(!calls.includes('set_session_policy'));
    await idle.fill('600');
    const [reply] = await Promise.all([
      page.waitForResponse(response => response.request().postDataJSON()?.method === 'set_session_policy'),
      save.click(),
    ]);
    assert.equal(reply.status(), 200);
    assert.deepEqual(reply.request().postDataJSON().args, [600]);
    assert.equal(reply.request().headers()['if-match'], '43');
    assert.equal(reply.request().headers()['x-sefel-user-activity'], '1');
    await page.getByText('Cambio confirmado por el servidor.').waitFor();
  }, { role: 'Administrador principal', rpcHeaders: { 'X-SEFEL-Revision': '43', 'Access-Control-Expose-Headers': 'X-SEFEL-Revision' }, replies: {
    session_policy: { idle_seconds: 900, min_idle_seconds: 300, max_idle_seconds: 1800, absolute_seconds: 1800 },
    set_session_policy: { idle_seconds: 600, absolute_seconds: 1800 },
  } });
  await run('CSV conserva 0.49 y descripción con tilde, ñ y coma, pantalla muestra $ 0,49', async (page) => {
    await page.locator('nav a[href="/reports"]').click();
    const row = page.getByRole('row').filter({ hasText: fixture.name });
    await row.waitFor();
    assert.match(await row.innerText(), /\$\s*0,49/);
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /Exportar.*CSV/i }).click()]);
    const stream = await download.createReadStream();
    const chunks = [];
    for await (const chunk of stream) chunks.push(chunk);
    const csv = Buffer.concat(chunks).toString('utf8');
    assert(csv.includes('"' + fixture.name + '"'));
    assert(csv.includes('"0.49"'));
  });
  await run('CSV de cubicaciones conserva costo unitario exacto D-01 y subtotal', async (page) => {
    await page.locator('nav a[href="/reports"]').click();
    await page.getByRole('combobox').click();
    await page.getByRole('option', { name: /Presupuesto Detallado y Cubicaciones/ }).click();
    await page.getByRole('combobox').filter({ hasText: 'Elegir presupuesto registrado' }).click();
    await page.getByRole('option', { name: /PRES-001/ }).click();
    const row = page.getByRole('row').filter({ hasText: 'Partida de precisión' });
    await row.waitFor();
    assert.match(await row.innerText(), /0,0049000098000049/);
    assert.match(await row.innerText(), /0,49/);

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: /Exportar.*CSV/i }).click(),
    ]);
    const chunks = [];
    for await (const chunk of await download.createReadStream()) chunks.push(chunk);
    const csv = Buffer.concat(chunks).toString('utf8');
    assert.match(download.suggestedFilename(), /^Presupuesto_PRES-001_/);
    assert(csv.split('\r\n').some((line) =>
      line.endsWith('"PART-001","Partida de precisión","m","100","0.0049000098000049","0.49"')
    ));
  }, { replies: {
    budget_summaries: [{ id: 1, code: 'PRES-001', project: 'Obra ficticia Ñuble', client: '', date: '2026-12-04', status: 'Borrador', total: money('0.49') }],
    lines: [{ id: 1, code: 'PART-001', name: 'Partida de precisión', unit: 'm', quantity: money('100'), unit_price: money('0.0049000098000049'), subtotal: money('0.49') }],
  } });
  const lines = [{ id: 1, code: 'PART-001', name: 'Partida de precisión', unit: 'm', quantity: money('100'), unit_price: money('0.0049'), subtotal: money('0.49') }];
  await run('Reportes actualiza el detalle de presupuesto sin reiniciar', async (page) => {
    await page.locator('nav a[href="/reports"]').click();
    await page.getByRole('combobox').click();
    await page.getByRole('option', { name: /Presupuesto Detallado y Cubicaciones/ }).click();
    await page.getByRole('combobox').filter({ hasText: 'Elegir presupuesto registrado' }).click();
    await page.getByRole('option', { name: /PRES-001/ }).click();
    const row = page.getByRole('row').filter({ hasText: 'Partida de precisión' });
    await row.waitFor();
    assert.match(await row.innerText(), /0,49/);
    lines[0] = { ...lines[0], subtotal: money('0.98') };
    await page.getByRole('row').filter({ hasText: 'Partida de precisión' }).getByText(/0,98/).waitFor({ timeout: 12000 });
  }, { replies: {
    budget_summaries: [{ id: 1, code: 'PRES-001', project: 'Obra ficticia', client: '', date: '2026-12-04', status: 'Borrador', total: money('0.49') }],
    lines,
  } });
  await run('Configuración muestra la versión consultada sin afirmar firma', async (page) => {
    await page.locator('nav a[href="/settings"]').click();
    await page.getByText('Comprueba la conexión para consultar la versión').waitFor();
    await page.getByRole('button', { name: 'Comprobar Conexión' }).click();
    await page.getByText('SEFEL 1.8.0-rc7', { exact: true }).waitFor();
    await page.getByText(/Funciones sujetas a la versión instalada/).waitFor();
    assert.equal(await page.getByText(/API compatible/).count(), 0);
    assert.equal(await page.getByText(/firma Authenticode de confianza/i).count(), 0);
  }, { healthVersion: '1.8.0-rc7' });
  await run('Configuración identifica un servidor incompatible', async (page) => {
    await page.locator('nav a[href="/settings"]').click();
    await page.getByRole('button', { name: 'Comprobar Conexión' }).click();
    await page.getByText(/Incompatible: Servidor incompatible/).waitFor();
    assert.equal(await page.getByText(/API compatible/).count(), 0);
  }, { healthVersion: '1.7.0' });
  await run('Login refleja caída y recuperación al comprobar conexión', async (page) => {
    await page.goto(origin + '/login');
    await page.getByText(/Servidor Central .* Conectado/).waitFor();
    let offline = true;
    await page.route('**/health', route => offline ? route.abort() : route.fulfill({ json: { service: 'SEFEL', version: '1.8.0-rc5' } }));
    await page.getByRole('button', { name: 'Configuración de Servidor Central' }).click();
    await page.getByRole('button', { name: 'Probar', exact: true }).click();
    await page.getByText('Sin conexión. Revisa tu red.').waitFor();
    offline = false;
    await page.getByRole('button', { name: 'Probar', exact: true }).click();
    await page.getByText(/Servidor Central .* Conectado/).waitFor();
    await page.getByText(/Funciones sujetas a la versión instalada/).waitFor();
    assert.equal(await page.getByText(/API compatible/i).count(), 0);
  });
  await run('Login informa una respuesta de estado malformada sin fallar', async (page) => {
    await page.route('**/health', route => route.fulfill({ json: { service: 'SEFEL', version: 18 } }));
    await page.goto(origin + '/login');
    await page.getByText('Respuesta inesperada del servidor. Revisa la configuración.').waitFor();
    await page.getByRole('button', { name: /Configuración de Servidor Central/ }).click();
    await page.getByText(/respuesta de estado inválida/i).waitFor();
    assert(await page.locator('#username').isVisible());
    assert(await page.locator('#password').isVisible());
  });
  for (const [width, height] of [[1366, 768], [1920, 1080]]) {
    for (const scale of [1, 1.25]) {
      await run(`Login visible ${width}x${height}, escala de dispositivo ${scale}`, async (page) => {
        await page.goto(origin + '/login');
        assert(await page.locator('#username').isVisible());
        assert(await page.locator('#password').isVisible());
        const submit = await page.locator('button[type=submit]').boundingBox();
        assert(submit && submit.y >= 0 && submit.y + submit.height <= height);
        assert.equal(await page.getByRole('button', { name: /crear cuenta/i }).count(), 0);
      }, { viewport: { width, height }, scale });
    }
  }
  await browser.close();
  process.exitCode = failed ? 1 : 0;
})().catch(error => { console.error(error); process.exitCode = 1; });
