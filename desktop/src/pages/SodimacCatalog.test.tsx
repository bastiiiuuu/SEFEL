import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import * as api from '../services/api';
import { SodimacCatalog } from './SodimacCatalog';

vi.mock('../services/api', () => ({ getClientCapabilities: vi.fn(), getSodimacCatalog: vi.fn(), refreshSodimacCatalog: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });

function open(canRefresh = true) {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })}><SodimacCatalog account="admin" canRefresh={canRefresh} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Productos Sodimac' }));
}

it('busca por nombre y mantiene explícitos los distintos precios', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: '2026-12-19T12:00:00Z', categories: ['construccion'], coverage: 'primera_pagina', products: [
    { name: 'Cemento 25 kg', url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', prices_clp: ['5000', '6000'], sku_id: 'SKU-123' },
    { name: 'Clavos', url: 'https://www.sodimac.cl/sodimac-cl/articulo/2/clavos', prices_clp: ['1000'] },
  ] });
  open();
  expect(await screen.findByText('Cemento 25 kg')).toBeInTheDocument();
  expect(screen.getByText(/Muestra parcial/)).toBeInTheDocument();
  expect(screen.getByText(/Revisa las condiciones/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Buscar producto'), { target: { value: 'cemento' } });
  expect(screen.getByText('Cemento 25 kg')).toBeInTheDocument();
  expect(screen.queryByText('Clavos')).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Buscar producto'), { target: { value: 'SKU-123' } });
  expect(screen.getByText('Cemento 25 kg')).toBeInTheDocument();
  expect(screen.getByText('SKU: SKU-123')).toBeInTheDocument();
});

it('conserva lo visible si falla una actualización', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: '2026-12-19T12:00:00Z', categories: [], coverage: 'primera_pagina', products: [{ name: 'Cemento 25 kg', url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', prices_clp: ['5000'] }] });
  vi.mocked(api.refreshSodimacCatalog).mockRejectedValue(new Error('sin conexión'));
  open();
  await screen.findByText('Cemento 25 kg');
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar productos' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('El catálogo guardado se conserva');
  expect(screen.getByText('Cemento 25 kg')).toBeInTheDocument();
});

it('no muestra actualización a quien no tiene permiso', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: null, categories: [], coverage: 'sin_actualizar', products: [] });
  open(false);
  await screen.findByText(/Aún no se ha actualizado/);
  expect(screen.queryByRole('button', { name: 'Actualizar productos' })).not.toBeInTheDocument();
});

it('permite recorrer todos los resultados y reinicia la página al buscar', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: null, categories: [], coverage: 'muestra_parcial', products: Array.from({ length: 51 }, (_, index) => ({ name: `Producto ${index + 1}`, url: `https://www.sodimac.cl/sodimac-cl/articulo/${index + 1}/producto`, prices_clp: ['1000'] })) });
  open();
  await screen.findByText('Producto 1');
  expect(screen.queryByText('Producto 51')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Siguiente' }));
  expect(screen.getByText('Producto 51')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Buscar producto'), { target: { value: 'Producto 1' } });
  expect(screen.getByText('Producto 1')).toBeInTheDocument();
});

it('permite elegir explícitamente un precio para preparar un nuevo recurso', async () => {
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: '2026-12-19T12:00:00Z', categories: ['construccion'], coverage: 'muestra_parcial', products: [{ name: 'Cemento 25 kg', url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', prices_clp: ['5000', '6000'] }] });
  const use = vi.fn();
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><SodimacCatalog account="admin" canRefresh onUse={use} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Productos Sodimac' }));
  await screen.findByText('Cemento 25 kg');
  expect(use).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: /Usar.*6\.000,00.*nuevo recurso/ }));
  expect(use).toHaveBeenCalledWith('Cemento 25 kg', '6000', { url: 'https://www.sodimac.cl/sodimac-cl/articulo/1/cemento', sku: '', observedAt: '2026-12-19T12:00:00Z' });
});
