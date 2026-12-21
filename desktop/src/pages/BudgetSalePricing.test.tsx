import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Decimal } from 'decimal.js';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { BudgetSalePricing } from './BudgetSalePricing';

vi.mock('../services/api', () => ({
  getApiBaseUrl: () => 'https://example.invalid/v1',
  getClientCapabilities: vi.fn(), getBudgetSalePricing: vi.fn(), setBudgetSalePricing: vi.fn(),
  getBudgetTaxComponents: vi.fn(), setBudgetComponentTax: vi.fn(),
  getBudget: vi.fn(), getLines: vi.fn(), getTotalSnapshot: vi.fn(),
}));
const sale = { direct_cost: '80000.00', overhead: '5000.00', profit: '15000.00', net: '100000.00', vat: '19000.00', gross_total: '119000.00', vat_rate: '0.19', gross_override: '119000.00' };
function open(revision = 'budget-1') {
  const reload = vi.fn().mockResolvedValue(true);
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><BudgetSalePricing budgetId={7} account="admin" revision={revision} readOnly={false} blocked={false} reload={reload} onLockChange={() => {}} /></QueryClientProvider>);
  return reload;
}
beforeEach(() => {
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.resetAllMocks(); });

it('muestra el desglose del servidor y guarda el precio final con su revisión', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.mocked(api.getBudget).mockResolvedValue({ budget: { id: 7 } as never, revision: 'budget-1' });
  vi.mocked(api.getLines).mockResolvedValue({ budgetId: 7, lines: [], revision: 'budget-1' });
  vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('80000'), revision: 'budget-1' });
  vi.mocked(api.setBudgetSalePricing).mockResolvedValue(null);
  const reload = open();
  expect(await screen.findByText('$ 119.000,00')).toBeInTheDocument();
  expect(screen.getByText('$ 19.000,00')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.change(screen.getByLabelText('Total a cobrar con IVA incluido'), { target: { value: '238000,00' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  await waitFor(() => expect(api.setBudgetSalePricing).toHaveBeenCalledWith(7, '238000.00', '5000.00', 'budget-1'));
  await screen.findByText('Precio de venta guardado.');
  expect(reload).toHaveBeenCalledWith('budget-1');
});

it('muestra los costos clasificados calculados por el servidor', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: { ...sale, costs_by_category: { Material: '50000.00', 'Mano de obra': '20000.00', 'Ingeniería': '10000.00' } }, revision: 'budget-1' });
  open();
  expect(await screen.findByText('Detalle de costos')).toBeInTheDocument();
  expect(screen.getByText('Detalle de costos')).not.toBeVisible();
  fireEvent.click(screen.getByText('Ver desglose de costos e IVA'));
  expect(screen.getByText('Detalle de costos')).toBeVisible();
  expect(screen.getByText('$ 50.000,00')).toBeInTheDocument();
  expect(screen.getByText('$ 20.000,00')).toBeInTheDocument();
  expect(screen.getByText('$ 10.000,00')).toBeInTheDocument();
});

it('pide clasificar los costos cuando aún no hay un cálculo tributario', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1', 'budget-tax-components-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: null, revision: 'budget-1' });
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue({ components: [{ id: 2, name: 'Arena', category: 'Material', tax_treatment: null }], revision: 'budget-1' });
  open();
  expect(await screen.findByText(/revisa los costos pendientes/)).toBeInTheDocument();
  fireEvent.click(await screen.findByText(/Revisar IVA de los costos/));
  expect(await screen.findByLabelText('Tratamiento de IVA: Arena')).toBeEnabled();
  expect(screen.queryByRole('button', { name: 'Editar precio de venta' })).not.toBeInTheDocument();
});

it('bloquea el guardado si el desglose no corresponde a la revisión', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-antigua' });
  open();
  expect(await screen.findByRole('alert')).toHaveTextContent('otra revisión');
  expect(screen.getByRole('button', { name: 'Editar precio de venta' })).toBeDisabled();
  expect(api.setBudgetSalePricing).not.toHaveBeenCalled();
});

it('bloquea nuevos intentos cuando no se puede confirmar la escritura', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.mocked(api.setBudgetSalePricing).mockRejectedValue(new Error('conexión interrumpida'));
  open();
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  expect(await screen.findByText(/Hay un cambio de precio sin confirmar/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar precio' })).toBeDisabled();
  expect(api.setBudgetSalePricing).toHaveBeenCalledTimes(1);
});

it('no habilita el editor si la base tributaria todavía no está confirmada', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1']);
  open();
  expect(await screen.findByText(/confirme la base tributaria/)).toBeInTheDocument();
  expect(api.getBudgetSalePricing).not.toHaveBeenCalled();
  expect(api.setBudgetSalePricing).not.toHaveBeenCalled();
});

it('informa que no se envió el cambio si no se puede guardar el marcador local', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('almacenamiento no disponible'); });
  open();
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  expect(await screen.findByText(/No se envió el cambio/)).toBeInTheDocument();
  expect(api.setBudgetSalePricing).not.toHaveBeenCalled();
});

it('bloquea el precio si no se puede leer el estado de recuperación', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.spyOn(localStorage, 'getItem').mockImplementation(() => { throw new Error('sin acceso'); });
  open();
  expect(await screen.findByText(/Hay un cambio de precio sin confirmar/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Editar precio de venta' })).toBeDisabled();
  expect(api.setBudgetSalePricing).not.toHaveBeenCalled();
});

it('bloquea el formulario si cambia la revisión mientras se edita', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const reload = vi.fn().mockResolvedValue(true);
  const lock = vi.fn();
  const view = render(<QueryClientProvider client={client}><BudgetSalePricing budgetId={7} account="admin" revision="budget-1" readOnly={false} blocked={false} reload={reload} onLockChange={lock} /></QueryClientProvider>);
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  expect(lock).toHaveBeenLastCalledWith(true);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-2' });
  view.rerender(<QueryClientProvider client={client}><BudgetSalePricing budgetId={7} account="admin" revision="budget-2" readOnly={false} blocked={false} reload={reload} onLockChange={lock} /></QueryClientProvider>);
  expect(await screen.findByText(/cambió mientras editabas/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar precio' })).toBeDisabled();
  expect(api.setBudgetSalePricing).not.toHaveBeenCalled();
});

it('mantiene el cambio pendiente si la recarga final corresponde a otra revisión', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.mocked(api.getBudget).mockResolvedValue({ budget: { id: 7 } as never, revision: 'budget-1' });
  vi.mocked(api.getLines).mockResolvedValue({ budgetId: 7, lines: [], revision: 'budget-1' });
  vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('80000'), revision: 'budget-1' });
  vi.mocked(api.setBudgetSalePricing).mockResolvedValue(null);
  const reload = vi.fn().mockResolvedValue(false);
  render(<QueryClientProvider client={new QueryClient()}><BudgetSalePricing budgetId={7} account="admin" revision="budget-1" readOnly={false} blocked={false} reload={reload} onLockChange={() => {}} /></QueryClientProvider>);
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  expect(await screen.findByText(/Hay un cambio de precio sin confirmar/)).toBeInTheDocument();
  expect(reload).toHaveBeenCalledWith('budget-1');
  expect(screen.getByRole('button', { name: 'Guardar precio' })).toBeDisabled();
});

it('conserva el bloqueo si falla el registro local de la revisión', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.mocked(api.getBudget).mockResolvedValue({ budget: { id: 7 } as never, revision: 'budget-1' });
  vi.mocked(api.getLines).mockResolvedValue({ budgetId: 7, lines: [], revision: 'budget-1' });
  vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('80000'), revision: 'budget-1' });
  vi.mocked(api.setBudgetSalePricing).mockRejectedValue(new Error('conexión interrumpida'));
  open();
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  await screen.findByText(/Hay un cambio de precio sin confirmar/);
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar importes' }));
  await screen.findByText(/Revisa los importes y confirma/);
  vi.spyOn(localStorage, 'removeItem').mockImplementation(() => { throw new Error('sin acceso'); });
  fireEvent.click(screen.getByRole('button', { name: 'Ya revisé los importes' }));
  expect(await screen.findByText(/bloqueo permanece activo/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar precio' })).toBeDisabled();
});

it('evita consultas de revisión simultáneas para un cambio incierto', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['budget-sale-pricing-v1', 'budget-sale-pricing-tax-basis-v1']);
  vi.mocked(api.getBudgetSalePricing).mockResolvedValue({ pricing: sale, revision: 'budget-1' });
  vi.mocked(api.setBudgetSalePricing).mockRejectedValue(new Error('sin conexión'));
  vi.mocked(api.getBudget).mockImplementation(() => new Promise(() => {}));
  open();
  fireEvent.click(await screen.findByRole('button', { name: 'Editar precio de venta' }));
  fireEvent.click(screen.getByRole('button', { name: 'Guardar precio' }));
  const retry = await screen.findByRole('button', { name: 'Actualizar importes' });
  fireEvent.click(retry);
  fireEvent.click(retry);
  expect(api.getBudget).toHaveBeenCalledTimes(1);
  expect(retry).toBeDisabled();
});
