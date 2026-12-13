import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import { getExpiringQuotes } from '../services/api';
import { ExpiringQuotes } from './ExpiringQuotes';
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'manager' } }) }));
vi.mock('../services/api', () => ({ getExpiringQuotes: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });
function open() { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><ExpiringQuotes /></QueryClientProvider>); fireEvent.click(screen.getByRole('button', { name: 'Consultar vencimientos' })); }
it('consulta con fecha y margen explícitos sin inventar resultados', async () => {
  vi.mocked(getExpiringQuotes).mockResolvedValue([{ id: 1, code: 'PRE-1', project: 'Obra', client: 'Cliente', days: 30, valid_from: '2028-02-01', valid_until: '2028-03-01', days_remaining: 10, status: 'vence_pronto', project_state: null }]);
  open(); expect(getExpiringQuotes).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Fecha de consulta'), { target: { value: '2028-02-20' } });
  fireEvent.change(screen.getByLabelText('Margen en días'), { target: { value: '10' } }); fireEvent.click(screen.getByRole('button', { name: 'Consultar' }));
  expect(await screen.findByText(/PRE-1 · Obra/)).toBeInTheDocument(); expect(getExpiringQuotes).toHaveBeenCalledWith('2028-02-20', 10);
  fireEvent.change(screen.getByLabelText('Margen en días'), { target: { value: '5' } }); expect(screen.queryByText(/PRE-1 · Obra/)).not.toBeInTheDocument();
});
it('expone el error y no presenta datos anteriores', async () => {
  vi.mocked(getExpiringQuotes).mockRejectedValue(new Error('denegado')); open();
  fireEvent.change(screen.getByLabelText('Fecha de consulta'), { target: { value: '2028-02-20' } }); fireEvent.change(screen.getByLabelText('Margen en días'), { target: { value: '10' } }); fireEvent.click(screen.getByRole('button', { name: 'Consultar' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo consultar');
});

it('acepta un margen con ceros iniciales sin ocultar el resultado', async () => {
  vi.mocked(getExpiringQuotes).mockResolvedValue([{ id: 1, code: 'PRE-1', project: 'Obra', client: 'Cliente', days: 30, valid_from: '2028-02-01', valid_until: '2028-03-01', days_remaining: 10, status: 'vence_pronto', project_state: null }]);
  open(); fireEvent.change(screen.getByLabelText('Fecha de consulta'), { target: { value: '2028-02-20' } });
  fireEvent.change(screen.getByLabelText('Margen en días'), { target: { value: '010' } }); fireEvent.click(screen.getByRole('button', { name: 'Consultar' }));
  expect(await screen.findByText(/PRE-1 · Obra/)).toBeInTheDocument(); expect(getExpiringQuotes).toHaveBeenCalledWith('2028-02-20', 10);
});
