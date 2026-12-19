import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { SodimacSearch } from './SodimacSearch';

vi.mock('../services/api', () => ({ getClientCapabilities: vi.fn(), searchSodimacReferences: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it('busca el SKU exacto y muestra que los precios son referencias guardadas', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-manual-v1']);
  vi.mocked(api.searchSodimacReferences).mockResolvedValue({ mode: 'manual', live_status: 'not_configured', references: [{ id: 1, resource_id: 4, resource_code: 'R-4', resource_name: 'Cemento', source: 'Sodimac', product_id: '123', sku_id: 'SKU-1', url: 'https://example.invalid', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2500, normalized_unit_price: '100.00', observed_at: '2026-12-18' }] });
  const selectResource = vi.fn();
  render(<QueryClientProvider client={new QueryClient()}><SodimacSearch account="admin" onResource={selectResource} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Buscar referencia Sodimac' }));
  expect(await screen.findByText(/consulta en vivo.*no está configurada/)).toBeInTheDocument();
  fireEvent.change(await screen.findByLabelText('SKU o identificador de producto'), { target: { value: 'SKU-1' } });
  fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  expect(await screen.findByText(/SKU-1/)).toBeInTheDocument();
  expect(api.searchSodimacReferences).toHaveBeenCalledWith('SKU-1');
  fireEvent.click(screen.getByRole('button', { name: 'Ver recurso' }));
  expect(selectResource).toHaveBeenCalledWith('R-4');
});

it('no busca si el servidor no anuncia la función', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue([]);
  render(<QueryClientProvider client={new QueryClient()}><SodimacSearch account="admin" onResource={() => {}} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Buscar referencia Sodimac' }));
  expect(await screen.findByText(/requiere una versión compatible/)).toBeInTheDocument();
  expect(api.searchSodimacReferences).not.toHaveBeenCalled();
});

it('permite reintentar la comprobación del servidor tras perder la conexión', async () => {
  vi.mocked(api.getClientCapabilities).mockRejectedValueOnce(new Error('sin conexión')).mockResolvedValueOnce(['sodimac-manual-v1']);
  render(<QueryClientProvider client={new QueryClient()}><SodimacSearch account="admin" onResource={() => {}} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Buscar referencia Sodimac' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Reintentar' }));
  expect(await screen.findByLabelText('SKU o identificador de producto')).toBeInTheDocument();
});

it('oculta referencias anteriores si falla una nueva consulta', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-manual-v1']);
  vi.mocked(api.searchSodimacReferences).mockResolvedValueOnce({ mode: 'manual', live_status: 'not_configured', references: [{ id: 1, resource_id: 4, resource_code: 'R-4', resource_name: 'Cemento', source: 'Sodimac', product_id: '123', sku_id: 'SKU-1', url: 'https://example.invalid', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2500, normalized_unit_price: '100.00', observed_at: '2026-12-18' }] }).mockRejectedValueOnce(new Error('sin conexión'));
  render(<QueryClientProvider client={new QueryClient()}><SodimacSearch account="admin" onResource={() => {}} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Buscar referencia Sodimac' }));
  fireEvent.change(await screen.findByLabelText('SKU o identificador de producto'), { target: { value: 'SKU-1' } });
  fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  expect(await screen.findByText(/Cemento/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('SKU o identificador de producto'), { target: { value: 'SKU-2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron consultar');
  expect(screen.queryByText(/Cemento/)).not.toBeInTheDocument();
});
