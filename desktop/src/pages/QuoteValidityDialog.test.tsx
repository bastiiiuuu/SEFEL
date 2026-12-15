import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import { getQuoteValidity } from '../services/api';
import { QuoteValidityDialog } from './QuoteValidityDialog';
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'manager' } }) }));
vi.mock('../services/api', () => ({ getQuoteValidity: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });
function open() { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><QuoteValidityDialog budgetId={7} /></QueryClientProvider>); fireEvent.click(screen.getByRole('button', { name: 'Consultar vigencia' })); fireEvent.change(screen.getByLabelText('Fecha de consulta'), { target: { value: '2028-03-02' } }); fireEvent.change(screen.getByLabelText('Margen en días'), { target: { value: '10' } }); fireEvent.click(screen.getByRole('button', { name: /^Consultar$/ })); }
it('identifica una cotización vencida sin alterar el documento', async () => { vi.mocked(getQuoteValidity).mockResolvedValue({ status: 'vencida', days: 30, valid_from: '2028-02-01', valid_until: '2028-03-01', days_remaining: -1 }); open(); expect(await screen.findByText('Vencida')).toBeInTheDocument(); expect(getQuoteValidity).toHaveBeenCalledWith(7, '2028-03-02', 10); expect(screen.getByText(/documento emitido no se modifica/)).toBeInTheDocument(); });
it('distingue documentos históricos sin vigencia registrada', async () => { vi.mocked(getQuoteValidity).mockResolvedValue({ status: 'sin_vigencia_registrada' }); open(); expect(await screen.findByText('Este documento no tiene vigencia registrada.')).toBeInTheDocument(); });
it('no muestra resultados cuando falla la autorización o conexión', async () => { vi.mocked(getQuoteValidity).mockRejectedValue(new Error('sin permiso')); open(); expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo consultar'); expect(screen.queryByText('Vencida')).not.toBeInTheDocument(); });
