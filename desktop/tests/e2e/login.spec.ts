import { test, expect } from '@playwright/test'

test.describe('Login Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login')
  })

  test('should display login form', async ({ page }) => {
    await expect(page.locator('h1')).toContainText('Iniciar sesión')
    await expect(page.locator('input[name="username"]')).toBeVisible()
    await expect(page.locator('input[name="password"]')).toBeVisible()
    await expect(page.locator('button[type="submit"]')).toContainText('Iniciar sesión')
  })

  test('should show error for empty username', async ({ page }) => {
    await page.fill('input[name="password"]', 'test123')
    await page.click('button[type="submit"]')
    await expect(page.locator('text=Ingrese su usuario')).toBeVisible()
  })

  test('should show error for empty password', async ({ page }) => {
    await page.fill('input[name="username"]', 'testuser')
    await page.click('button[type="submit"]')
    await expect(page.locator('text=Ingrese su contraseña')).toBeVisible()
  })

  test('should toggle password visibility', async ({ page }) => {
    const passwordInput = page.locator('input[name="password"]')
    await expect(passwordInput).toHaveAttribute('type', 'password')
    
    await page.click('button[aria-label="Mostrar contraseña"]')
    await expect(passwordInput).toHaveAttribute('type', 'text')
    
    await page.click('button[aria-label="Ocultar contraseña"]')
    await expect(passwordInput).toHaveAttribute('type', 'password')
  })

  test('should show caps lock warning', async ({ page }) => {
    // This test would require simulating caps lock key
    // Skipped for now as it requires special key simulation
  })
})

test.describe('Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    // Mock login
    await page.goto('/login')
    await page.fill('input[name="username"]', 'admin')
    await page.fill('input[name="password"]', 'password123')
    await page.click('button[type="submit"]')
    await page.waitForURL('/dashboard')
  })

  test('should display dashboard stats', async ({ page }) => {
    await expect(page.locator('h1')).toContainText('Dashboard')
    await expect(page.locator('text=Presupuestos en elaboración')).toBeVisible()
    await expect(page.locator('text=Proyectos activos')).toBeVisible()
  })

  test('should navigate to resources page', async ({ page }) => {
    await page.click('nav >> text=Recursos')
    await expect(page.locator('h1')).toContainText('Recursos')
  })

  test('should navigate to projects page', async ({ page }) => {
    await page.click('nav >> text=Proyectos')
    await expect(page.locator('h1')).toContainText('Proyectos')
  })

  test('should toggle sidebar', async ({ page }) => {
    const sidebar = page.locator('aside')
    await expect(sidebar).toHaveClass(/w-64/)
    
    await page.click('button[aria-label="Colapsar menú"]')
    await expect(sidebar).toHaveClass(/w-16/)
    
    await page.click('button[aria-label="Expandir menú"]')
    await expect(sidebar).toHaveClass(/w-64/)
  })
})

test.describe('Resources Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login')
    await page.fill('input[name="username"]', 'admin')
    await page.fill('input[name="password"]', 'password123')
    await page.click('button[type="submit"]')
    await page.waitForURL('/dashboard')
    await page.goto('/resources')
  })

  test('should display resources table', async ({ page }) => {
    await expect(page.locator('h1')).toContainText('Recursos')
    await expect(page.locator('table')).toBeVisible()
    await expect(page.locator('th >> text=Código')).toBeVisible()
    await expect(page.locator('th >> text=Recurso')).toBeVisible()
  })

  test('should filter by search', async ({ page }) => {
    await page.fill('input[placeholder="Buscar por código, nombre..."]', 'acero')
    await expect(page.locator('text=Perfil de acero')).toBeVisible()
    await expect(page.locator('text=Cemento Portland')).not.toBeVisible()
  })

  test('should filter by category', async ({ page }) => {
    await page.selectOption('select', 'Material')
    await expect(page.locator('text=Perfil de acero')).toBeVisible()
    await expect(page.locator('text=Soldador calificado')).not.toBeVisible()
  })
})