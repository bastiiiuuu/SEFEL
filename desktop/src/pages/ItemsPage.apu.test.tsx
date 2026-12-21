import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { expect, it, vi } from 'vitest';
import { ItemsPage } from './ItemsPage';

const mocks = vi.hoisted(() => ({ unlink: vi.fn().mockResolvedValue(undefined) }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ permissions: { catalog: true } }) }));
vi.mock('../hooks/useQueries', () => ({
  useItems: () => ({ data: [{ id: 12, code: 'PAR-000012', name: 'Pintura', description: 'Pintar', unit: 'm²', active: 1 }], isLoading: false, error: null }),
  useAPUs: () => ({ data: [] }),
  useItemAPUs: () => ({ data: [{ id: 14, code: 'APU-000014', name: 'Pintura 4 caras', unit: 'm²', active: 1, factor: '1.0' }] }),
  useItemCost: () => ({ data: '45700' }),
  useSaveItem: () => ({ mutateAsync: vi.fn() }),
  useLinkAPU: () => ({ mutateAsync: vi.fn() }),
  useUnlinkAPU: () => ({ mutateAsync: mocks.unlink, isPending: false }),
}));

it('muestra los datos devueltos por item_apus y desvincula el identificador correcto', async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ItemsPage /></MemoryRouter></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: /Estructurar APU/ }));
  const row = screen.getByText('APU-000014').closest('tr');
  expect(row).not.toBeNull();
  if (!row) throw new Error('No se encontró la fila del APU');
  expect(within(row).getByText('Pintura 4 caras')).toBeTruthy();
  expect(within(row).getByText('m²')).toBeTruthy();
  fireEvent.click(within(row).getByTitle('Desvincular APU'));
  await waitFor(() => expect(mocks.unlink).toHaveBeenCalledWith({ iid: 12, aid: 14 }));
});
