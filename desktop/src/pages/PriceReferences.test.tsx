import { cleanup, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import type { Resource } from '../types/api';
import { getPriceReferences } from '../services/api';
import { PriceReferences } from './PriceReferences';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'manager' } }) }));
vi.mock('../services/api', () => ({ getPriceReferences: vi.fn() }));
const resource = { id: 8, name: 'Cemento' } as Resource;
function open() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><PriceReferences resource={resource} canEdit={false} onClose={() => {}} /></QueryClientProvider>);
}
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it('consulta el recurso y distingue los valores externos del precio del catálogo', async () => {
  vi.mocked(getPriceReferences).mockResolvedValue([{ id: 1, resource_id: 8, source: 'Proveedor', product_id: '1', sku_id: 'SKU-5', url: 'https://example.invalid/1', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2590, normalized_unit_price: '103.6000', observed_at: '2026-12-13' }]);
  open();
  expect(await screen.findByText(/SKU-5/)).toBeInTheDocument();
  expect(getPriceReferences).toHaveBeenCalledWith(8);
  expect(screen.getByText(/no modifican el catálogo/)).toBeInTheDocument();
  expect(screen.getByText(/103,60/)).toBeInTheDocument();
});

it('muestra un error sin presentar datos anteriores como actuales', async () => {
  vi.mocked(getPriceReferences).mockRejectedValue(new Error('denegado'));
  open();
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron consultar');
  expect(screen.queryByText(/SKU-5/)).not.toBeInTheDocument();
});
