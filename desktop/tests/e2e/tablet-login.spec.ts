import { expect, test, type Page } from '@playwright/test';

class LoginPage {
  constructor(private readonly page: Page) {}

  async open() {
    await this.page.goto('/login');
    await expect(this.page.getByLabel('Usuario o RUT Chileno')).toBeVisible();
  }

  async checkTouchTargets() {
    const username = this.page.getByLabel('Usuario o RUT Chileno');
    const password = this.page.getByLabel('Contraseña', { exact: true });
    const submit = this.page.getByRole('button', { name: 'Iniciar sesión' });
    for (const target of [username, password, submit]) {
      await expect(target).toBeVisible();
      const box = await target.boundingBox();
      expect(box?.height).toBeGreaterThanOrEqual(44);
    }
    const overflow = await this.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    expect(overflow).toBe(false);
  }
}

for (const [orientation, viewport] of [
  ['vertical', { width: 800, height: 1280 }],
  ['horizontal', { width: 1280, height: 800 }],
] as const) {
  test.describe(`Inicio de sesión en tablet ${orientation}`, () => {
    test.use({ viewport, hasTouch: true });
    test('mantiene visibles y accesibles los controles principales', async ({ page }) => {
      const login = new LoginPage(page);
      await login.open();
      await login.checkTouchTargets();
    });
  });
}
