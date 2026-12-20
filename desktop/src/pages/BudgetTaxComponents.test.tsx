import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { BudgetTaxComponents } from './BudgetTaxComponents';

vi.mock('../services/api', () => ({ getApiBaseUrl: () => 'https://example.invalid/v1', getBudgetTaxComponents: vi.fn(), setBudgetComponentTax: vi.fn(), setBudgetComponentCategory: vi.fn() }));
const first: Awaited<ReturnType<typeof api.getBudgetTaxComponents>> = { components: [{ id: 2, name: 'Arena', category: 'Material', tax_treatment: null }], revision: 'budget-1' };
function open(revision = 'budget-1') {
  const reload = vi.fn().mockResolvedValue(true);
  const lock = vi.fn();
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><BudgetTaxComponents budgetId={7} account="owner" revision={revision} readOnly={false} blocked={false} reload={reload} onLockChange={lock} /></QueryClientProvider>);
  return { reload, lock };
}
beforeEach(() => {
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation(key => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation(key => { values.delete(key); });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.resetAllMocks(); });

it('muestra un resumen de costos pendientes sin saturar la pantalla', async () => {
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue(first);
  open();
  const summary = await screen.findByText(/Revisar IVA de los costos/);
  expect(summary).toHaveTextContent('1 recurso pendiente');
  expect(screen.getByLabelText('Tratamiento de IVA: Arena')).not.toBeVisible();
  fireEvent.click(summary);
  expect(screen.getByLabelText('Tratamiento de IVA: Arena')).toBeVisible();
  expect(api.setBudgetComponentTax).not.toHaveBeenCalled();
});

it('guarda la clasificación usando la revisión mostrada y recarga el presupuesto', async () => {
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue(first);
  vi.mocked(api.setBudgetComponentTax).mockResolvedValue(null);
  const { reload } = open();
  fireEvent.click(await screen.findByText(/Revisar IVA de los costos/));
  const select = await screen.findByLabelText('Tratamiento de IVA: Arena');
  fireEvent.change(select, { target: { value: 'creditable_included' } });
  await waitFor(() => expect(api.setBudgetComponentTax).toHaveBeenCalledWith(7, 2, 'creditable_included', 'budget-1'));
  expect(await screen.findByText('Tratamiento guardado.')).toBeInTheDocument();
  expect(reload).toHaveBeenCalledWith('budget-1');
});

it('bloquea la edición si la revisión no coincide', async () => {
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue(first);
  open('budget-2');
  fireEvent.click(await screen.findByText(/Revisar IVA de los costos/));
  expect(await screen.findByLabelText('Tratamiento de IVA: Arena')).toBeDisabled();
  expect(api.setBudgetComponentTax).not.toHaveBeenCalled();
});

it('bloquea otros cambios si la respuesta no confirma el guardado', async () => {
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue(first);
  vi.mocked(api.setBudgetComponentTax).mockRejectedValue(new Error('conexión perdida'));
  const { lock } = open();
  fireEvent.click(await screen.findByText(/Revisar IVA de los costos/));
  fireEvent.change(await screen.findByLabelText('Tratamiento de IVA: Arena'), { target: { value: 'full_cost' } });
  expect(await screen.findByText(/No se pudo confirmar el cambio/)).toBeInTheDocument();
  expect(screen.getByLabelText('Tratamiento de IVA: Arena')).toBeDisabled();
  expect(lock).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar y revisar costos' }));
  expect(await screen.findByText('Datos actualizados. Revisa los tratamientos.')).toBeInTheDocument();
});

it('permite distinguir la ingeniería de otra mano de obra', async () => {
  vi.mocked(api.getBudgetTaxComponents).mockResolvedValue({ components: [{ id: 3, name: 'Ingeniero', category: 'Mano de obra', cost_category: 'Mano de obra', tax_treatment: 'full_cost' }], revision: 'budget-1' });
  vi.mocked(api.setBudgetComponentCategory).mockResolvedValue(null);
  open();
  fireEvent.click(await screen.findByText(/Revisar IVA de los costos/));
  fireEvent.change(await screen.findByLabelText('Tipo de costo: Ingeniero'), { target: { value: 'Ingeniería' } });
  await waitFor(() => expect(api.setBudgetComponentCategory).toHaveBeenCalledWith(7, 3, 'Ingeniería', 'budget-1'));
  expect(await screen.findByText('Tratamiento guardado.')).toBeInTheDocument();
});
