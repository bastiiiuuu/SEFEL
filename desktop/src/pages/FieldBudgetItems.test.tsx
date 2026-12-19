import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Decimal } from 'decimal.js';
import { afterEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { FieldBudgetItems } from './FieldBudgetItems';

vi.mock('../services/api', () => ({ getClientCapabilities: vi.fn(), getProjectBudgetLinks: vi.fn(), getProjectBudgetItems: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it('muestra partidas de presupuestos emitidos sin precios comerciales', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['project-budget-items-v1']);
  vi.mocked(api.getProjectBudgetLinks).mockResolvedValue([{ id: 8, code: 'PRE-8', project: 'Obra', status: 'Emitido' }, { id: 9, code: 'PRE-9', project: 'Obra', status: 'En elaboración' }]);
  vi.mocked(api.getProjectBudgetItems).mockResolvedValue({ id: 7, code: 'PRE-7', project: 'Obra', status: 'Emitido', lines: [{ line_id: 1, code: 'P-1', name: 'Excavación', unit: 'm³', quantity: new Decimal('4.5') }] });
  render(<QueryClientProvider client={new QueryClient()}><FieldBudgetItems projectId={3} baseBudgetId={7} account="terreno" /></QueryClientProvider>);
  expect(await screen.findByText('Excavación')).toBeInTheDocument();
  expect(api.getProjectBudgetItems).toHaveBeenCalledWith(3, 7);
  expect(screen.queryByText('PRE-9 · Obra')).not.toBeInTheDocument();
  expect(screen.queryByText(/Precio|Utilidad|IVA/)).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Presupuesto'), { target: { value: '8' } });
  expect(await screen.findByText('Excavación')).toBeInTheDocument();
  expect(api.getProjectBudgetItems).toHaveBeenCalledWith(3, 8);
});

it('no consulta partidas cuando el servidor no acredita la capacidad', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue([]);
  render(<QueryClientProvider client={new QueryClient()}><FieldBudgetItems projectId={3} baseBudgetId={7} account="terreno" /></QueryClientProvider>);
  expect(await screen.findByText(/necesita una versión compatible/)).toBeInTheDocument();
  expect(api.getProjectBudgetItems).not.toHaveBeenCalled();
});

it('permite reintentar la consulta cuando el servidor vuelve a estar disponible', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['project-budget-items-v1']);
  vi.mocked(api.getProjectBudgetLinks).mockResolvedValue([]);
  vi.mocked(api.getProjectBudgetItems).mockRejectedValueOnce(new Error('sin conexión')).mockResolvedValueOnce({ id: 7, code: 'PRE-7', project: 'Obra', status: 'Emitido', lines: [{ line_id: 1, code: 'P-1', name: 'Excavación', unit: 'm³', quantity: new Decimal('4.5') }] });
  render(<QueryClientProvider client={new QueryClient()}><FieldBudgetItems projectId={3} baseBudgetId={7} account="terreno" /></QueryClientProvider>);
  fireEvent.click(await screen.findByRole('button', { name: 'Reintentar partidas' }));
  expect(await screen.findByText('Excavación')).toBeInTheDocument();
});
