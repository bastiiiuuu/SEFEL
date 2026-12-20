import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import type { Resource } from '../types/api';
import * as api from '../services/api';
import { SupplierOffers } from './SupplierOffers';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'manager' } }) }));
vi.mock('../services/api', () => ({
  getApiBaseUrl: () => 'https://example.invalid/v1',
  getSupplierOffers: vi.fn(),
  getSupplierPriceChanges: vi.fn(),
  getClientCapabilities: vi.fn(),
  getSodimacCatalog: vi.fn(),
  refreshSodimacCatalog: vi.fn(),
}));
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.clearAllMocks();
});

it('prepara una oferta para un recurso existente sin aplicar cambios automáticamente', async () => {
  vi.mocked(api.getSupplierOffers).mockResolvedValue({ revision: '1', rows: [] });
  vi.mocked(api.getSupplierPriceChanges).mockResolvedValue([]);
  vi.mocked(api.getClientCapabilities).mockResolvedValue(['sodimac-public-catalog-v1']);
  vi.mocked(api.getSodimacCatalog).mockResolvedValue({ observed_at: '2026-12-19T12:00:00Z', categories: ['construccion'], coverage: 'muestra_parcial', products: [{ name: 'Cemento', sku_id: '456', url: 'https://www.sodimac.cl/sodimac-cl/articulo/123/cemento', prices_clp: ['5990'] }] });
  render(<QueryClientProvider client={new QueryClient()}><SupplierOffers resource={{ id: 8, name: 'Material', unit: 'un' } as Resource} suppliers={[]} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Ofertas' }));
  fireEvent.click(screen.getByRole('button', { name: 'Productos Sodimac' }));
  fireEvent.click(await screen.findByRole('button', { name: /Usar.*como oferta/ }));
  expect(screen.getByLabelText('SKU o referencia')).toHaveValue('456');
  expect(screen.getByLabelText('Precio publicado')).toHaveValue('5990');
  expect(screen.getByLabelText('Cantidad de presentación')).toHaveValue('');
  expect(screen.getByText(/Revisa el proveedor/)).toBeInTheDocument();
});

it('busca y recarga ofertas guardadas sin afirmar que consulta precios en vivo', async () => {
  vi.mocked(api.getSupplierOffers).mockResolvedValue({
    revision: '1',
    rows: [
      {
        id: 1,
        supplier_id: 1,
        supplier_name: 'Sodimac',
        sku: 'SKU-1',
        source: 'Sodimac',
        observed_on: '2026-12-17',
        package_quantity: '1',
        package_unit: 'un',
        published_price: '100',
        currency: 'CLP',
        price_basis: 'total',
        terms: '',
        status: 'vigente',
        normalized_price: '100',
        target_unit: 'un',
        catalog_price: null,
        comparison_key: null,
      },
      {
        id: 2,
        supplier_id: 2,
        supplier_name: 'Otro',
        sku: 'SKU-2',
        source: 'Otro',
        observed_on: '2026-12-18',
        package_quantity: '1',
        package_unit: 'un',
        published_price: '200',
        currency: 'CLP',
        price_basis: 'total',
        terms: '',
        status: 'vigente',
        normalized_price: '200',
        target_unit: 'un',
        catalog_price: null,
        comparison_key: null,
      },
    ],
  });
  vi.mocked(api.getSupplierPriceChanges).mockResolvedValue([]);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SupplierOffers
        resource={{ id: 8, name: 'Material', unit: 'un' } as Resource}
        suppliers={[]}
      />
    </QueryClientProvider>
  );
  fireEvent.click(screen.getByRole('button', { name: 'Ofertas' }));
  expect(await screen.findByText(/Sodimac · SKU-1/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Buscar proveedor o SKU/), {
    target: { value: 'sodimac' },
  });
  expect(screen.queryByText(/Otro · SKU-2/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar lista' }));
  expect(api.getSupplierOffers).toHaveBeenCalledTimes(2);
  expect(screen.getByText(/no consulta precios en vivo/)).toBeInTheDocument();
});
