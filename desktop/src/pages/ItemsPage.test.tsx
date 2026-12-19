import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { ItemsPage } from './ItemsPage';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ permissions: { catalog: true } }) }));
vi.mock('../hooks/useQueries', () => ({
  useItems: () => ({
    data: [
      { id: 1, code: 'P1', name: 'Anterior', description: 'Obra', unit: 'un', active: 1 },
      { id: 3, code: 'P3', name: 'Inactiva', description: 'Obra', unit: 'un', active: 0 },
      { id: 2, code: 'P2', name: 'Reciente', description: 'Obra', unit: 'un', active: 1 },
    ],
    isLoading: false,
    error: null,
  }),
  useAPUs: () => ({ data: [] }),
  useItemAPUs: () => ({ data: [] }),
  useItemCost: () => ({ data: null }),
  useSaveItem: () => ({ mutateAsync: vi.fn() }),
  useLinkAPU: () => ({ mutateAsync: vi.fn() }),
  useUnlinkAPU: () => ({ mutateAsync: vi.fn() }),
}));

afterEach(cleanup);

it('separa las partidas por estado y ordena las más recientes primero', () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <ItemsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
  const table = screen.getByRole('table');
  const names = () =>
    within(table)
      .getAllByRole('row')
      .slice(1)
      .map((row) => within(row).getAllByRole('cell')[1].textContent);
  expect(names()).toEqual(['Reciente', 'Anterior']);
  fireEvent.click(screen.getByRole('button', { name: 'Inactivas' }));
  expect(names()).toEqual(['Inactiva']);
});
