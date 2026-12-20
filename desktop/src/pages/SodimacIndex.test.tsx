import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { SodimacIndex } from './SodimacIndex';

vi.mock('../services/api', () => ({ getSodimacIndexedCatalog: vi.fn(), refreshSodimacIndexedCatalog: vi.fn(), stopSodimacIndexedCatalog: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it('busca en el servidor y transfiere el precio sin aplicarlo', async () => {
  vi.mocked(api.getSodimacIndexedCatalog).mockResolvedValue({ total: 1, status: 'idle', progress: [], products: [{ name: 'Cemento', sku_id: '123', url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', prices_clp: ['5990'], observed_at: '2026-12-19T12:00:00Z' }] });
  const onUse = vi.fn();
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><SodimacIndex account="admin" canRefresh onUse={onUse} useLabel="como oferta" /></QueryClientProvider>);
  expect(await screen.findByText('Cemento')).toBeInTheDocument();
  expect(screen.getByText('SKU: 123')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Buscar producto'), { target: { value: 'cemento' } });
  await waitFor(() => expect(api.getSodimacIndexedCatalog).toHaveBeenCalledWith('cemento', 0));
  fireEvent.click(await screen.findByRole('button', { name: /Usar.*como oferta/ }));
  expect(onUse).toHaveBeenCalledWith('Cemento', '5990', { url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', sku: '123', observedAt: '2026-12-19T12:00:00Z' });
});

it('permite detener una actualización en curso', async () => {
  vi.mocked(api.getSodimacIndexedCatalog).mockResolvedValue({ total: 0, status: 'updating', progress: [], products: [] });
  vi.mocked(api.stopSodimacIndexedCatalog).mockResolvedValue({ status: 'stopping' });
  render(<QueryClientProvider client={new QueryClient()}><SodimacIndex account="admin" canRefresh useLabel="en nuevo recurso" /></QueryClientProvider>);
  fireEvent.click(await screen.findByRole('button', { name: 'Detener actualización' }));
  await waitFor(() => expect(api.stopSodimacIndexedCatalog).toHaveBeenCalledOnce());
});
