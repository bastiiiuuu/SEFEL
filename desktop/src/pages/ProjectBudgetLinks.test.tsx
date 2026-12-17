import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, it, vi } from 'vitest';
import { ProjectBudgetLinks } from './ProjectBudgetLinks';
import * as api from '../services/api';

vi.mock('../services/api', () => ({
  getProjectBudgetLinks: vi.fn(), getBudgetSummaries: vi.fn(), getRevision: vi.fn(), linkProjectBudget: vi.fn(),
}));
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.getProjectBudgetLinks).mockResolvedValue([]);
  vi.mocked(api.getBudgetSummaries).mockResolvedValue([{ id: 2, code: 'PRE-2', project: 'Ampliación', status: 'En elaboración', client: '', date: '', total: '0' }]);
  vi.mocked(api.getRevision).mockResolvedValue(8);
  vi.mocked(api.linkProjectBudget).mockResolvedValue({ linked: true });
});
it('asocia el presupuesto seleccionado sin modificar los costos del proyecto', async () => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ProjectBudgetLinks projectId={5} baseBudgetId={1} /></QueryClientProvider>);
  expect(await screen.findByText(/no cambia su presupuesto base/i)).toBeTruthy();
  fireEvent.change(await screen.findByLabelText('Seleccionar presupuesto'), { target: { value: '2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Asociar' }));
  await waitFor(() => expect(api.linkProjectBudget).toHaveBeenCalledWith(5, 2, 8));
});

it('ofrece acceso al presupuesto asociado desde el proyecto', async () => {
  vi.mocked(api.getProjectBudgetLinks).mockResolvedValue([{ id: 2, code: 'PRE-2', project: 'Ampliación', status: 'En elaboración' }]);
  render(<MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ProjectBudgetLinks projectId={5} baseBudgetId={1} /></QueryClientProvider></MemoryRouter>);
  expect((await screen.findByRole('link', { name: /PRE-2/ })).getAttribute('href')).toBe('/budgets');
});
