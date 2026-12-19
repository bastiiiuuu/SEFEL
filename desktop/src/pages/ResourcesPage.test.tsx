import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { ResourcesPage } from './ResourcesPage';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ permissions: { catalog: true } }) }));
vi.mock('../hooks/useQueries', () => ({
  useResources: () => ({
    data: [
      {
        id: 1,
        code: 'R1',
        name: 'Anterior',
        active: 1,
        category: 'Material',
        unit: 'un',
        price: 1,
      },
      {
        id: 3,
        code: 'R3',
        name: 'Inactivo',
        active: 0,
        category: 'Material',
        unit: 'un',
        price: 2,
      },
      {
        id: 2,
        code: 'R2',
        name: 'Reciente',
        active: 1,
        category: 'Material',
        unit: 'un',
        price: 3,
      },
    ],
    isLoading: false,
    error: null,
  }),
  useContacts: () => ({ data: [] }),
  useSaveResource: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

afterEach(cleanup);

it('separa los recursos por estado y ordena los más recientes primero', () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <ResourcesPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
  const table = screen.getByRole('table');
  const rows = within(table).getAllByRole('row').slice(1);
  expect(rows.map((row) => within(row).getAllByRole('cell')[1].textContent)).toEqual([
    'Reciente',
    'Anterior',
  ]);
  fireEvent.click(screen.getByRole('button', { name: /Inactivos/ }));
  expect(within(within(table).getAllByRole('row')[1]).getAllByRole('cell')[1]).toHaveTextContent(
    'Inactivo'
  );
  expect(within(table).queryByText('Reciente')).not.toBeInTheDocument();
});
