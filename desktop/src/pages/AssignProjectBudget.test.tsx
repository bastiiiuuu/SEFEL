import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { AssignProjectBudget } from './AssignProjectBudget';

vi.mock('../services/api', () => ({ getBudgetSummaries: vi.fn(), getRevision: vi.fn(), assignProjectBudget: vi.fn() }));

it('asigna el presupuesto elegido con la revisión vigente', async () => {
  vi.mocked(api.getBudgetSummaries).mockResolvedValue([{ id: 2, code: 'PRE-2', project: 'Ensayo', client: '', date: '', status: 'En elaboración', total: '0' }]);
  vi.mocked(api.getRevision).mockResolvedValue(8);
  vi.mocked(api.assignProjectBudget).mockResolvedValue({ assigned: true });
  const done = vi.fn();
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><AssignProjectBudget projectId={5} onAssigned={done} /></QueryClientProvider>);
  await screen.findByRole('option', { name: /PRE-2/ });
  fireEvent.change(screen.getByLabelText('Presupuesto base'), { target: { value: '2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Asignar' }));
  await waitFor(() => expect(api.assignProjectBudget).toHaveBeenCalledWith(5, 2, 8));
  await waitFor(() => expect(done).toHaveBeenCalled());
});

it('impide repetir si no se puede confirmar el resultado', async () => {
  vi.mocked(api.getBudgetSummaries).mockResolvedValue([{ id: 2, code: 'PRE-2', project: 'Ensayo', client: '', date: '', status: 'En elaboración', total: '0' }]);
  vi.mocked(api.getRevision).mockResolvedValue(8);
  vi.mocked(api.assignProjectBudget).mockRejectedValue(new Error('Conexión interrumpida'));
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><AssignProjectBudget projectId={5} onAssigned={vi.fn()} /></QueryClientProvider>);
  await screen.findByRole('option', { name: /PRE-2/ });
  fireEvent.change(screen.getByLabelText('Presupuesto base'), { target: { value: '2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Asignar' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo confirmar el resultado');
  expect(screen.getByRole('button', { name: 'Asignar' })).toBeDisabled();
});
