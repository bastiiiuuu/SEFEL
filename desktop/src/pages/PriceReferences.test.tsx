import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import type { Resource } from '../types/api';
import { getPriceReferenceImpact, getPriceReferences } from '../services/api';
import { PriceReferences } from './PriceReferences';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'manager' } }) }));
vi.mock('../services/api', () => ({ getPriceReferences: vi.fn(), getPriceReferenceImpact: vi.fn() }));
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

it('muestra el impacto calculado por el servidor sin mutar datos', async () => {
  vi.mocked(getPriceReferences).mockResolvedValue([{ id: 1, resource_id: 8, source: 'Proveedor', product_id: '1', sku_id: 'SKU-5', url: 'https://example.invalid/1', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2590, normalized_unit_price: '103.6000', observed_at: '2026-12-13' }]);
  vi.mocked(getPriceReferenceImpact).mockResolvedValue({ resource_id: 8, resource_code: 'REC-8', current_master_price: '100', candidate_unit_price: '103.6000', delta: '3.6000', affected_apus: [{ id: 2, code: 'APU-2', name: 'Hormigón', consumption: '1' }], affected_draft_budgets: [{ id: 3, code: 'PRE-3', project: 'Obra' }], issued_budgets_modified: 0 });
  open(); fireEvent.click(await screen.findByRole('button', { name: 'Consultar impacto' }));
  expect(await screen.findByText(/APU-2 · Hormigón/)).toBeInTheDocument();
  expect(screen.getByText(/PRE-3 · Obra/)).toBeInTheDocument();
  expect(getPriceReferenceImpact).toHaveBeenCalledWith(8, '103.6000');
});

it('filtra las referencias guardadas y permite recargar la lista', async () => {
  vi.mocked(getPriceReferences).mockResolvedValue([
    { id: 1, resource_id: 8, source: 'Sodimac', product_id: '1', sku_id: 'SKU-5', url: 'https://example.invalid/1', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2590, normalized_unit_price: '103.6000', observed_at: '2026-12-13' },
    { id: 2, resource_id: 8, source: 'Otro proveedor', product_id: '2', sku_id: 'SKU-6', url: 'https://example.invalid/2', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 3000, normalized_unit_price: '120.0000', observed_at: '2026-12-14' },
  ]);
  open();
  expect(await screen.findByText(/SKU-5/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Buscar por proveedor o SKU/), { target: { value: 'sodimac' } });
  expect(screen.queryByText(/SKU-6/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar lista' }));
  expect(getPriceReferences).toHaveBeenCalledTimes(2);
  expect(screen.getByText(/no consulta precios en vivo/)).toBeInTheDocument();
});

it('retira el impacto anterior al recargar y no lo muestra si falla la consulta', async () => {
  vi.mocked(getPriceReferences).mockResolvedValueOnce([{ id: 1, resource_id: 8, source: 'Proveedor', product_id: '1', sku_id: 'SKU-5', url: 'https://example.invalid/1', package_quantity: '25', package_unit: 'kg', target_unit: 'kg', price_clp: 2590, normalized_unit_price: '103.6000', observed_at: '2026-12-13' }]).mockRejectedValueOnce(new Error('sin conexión'));
  vi.mocked(getPriceReferenceImpact).mockResolvedValue({ resource_id: 8, resource_code: 'REC-8', current_master_price: '100', candidate_unit_price: '103.6000', delta: '3.6000', affected_apus: [], affected_draft_budgets: [], issued_budgets_modified: 0 });
  open();
  fireEvent.click(await screen.findByRole('button', { name: 'Consultar impacto' }));
  expect(await screen.findByRole('region', { name: 'Impacto referencial' })).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar lista' }));
  await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('No se pudieron consultar'));
  expect(screen.queryByRole('region', { name: 'Impacto referencial' })).not.toBeInTheDocument();
});
