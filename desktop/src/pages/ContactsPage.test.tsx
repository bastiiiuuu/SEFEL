import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { ContactsPage } from './ContactsPage';

vi.mock('../hooks/useQueries', () => ({
  useContacts: () => ({
    data: [
      { id: 1, code: 'C1', name: 'Anterior', active: 1 },
      { id: 3, code: 'C3', name: 'Inactivo', active: 0 },
      { id: 2, code: 'C2', name: 'Reciente', active: 1 },
    ],
    isLoading: false,
    error: null,
  }),
  useSaveContact: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

afterEach(cleanup);

it('separa contactos activos e inactivos y presenta primero los más recientes', () => {
  const client = new QueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ContactsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
  expect(screen.queryByText('Inactivo')).not.toBeInTheDocument();
  const cards = screen.getAllByRole('heading', { level: 3 });
  expect(cards.map((card) => card.textContent)).toEqual(['Reciente', 'Anterior']);
  fireEvent.click(screen.getByRole('button', { name: /Inactivos/ }));
  expect(screen.getByRole('heading', { name: 'Inactivo' })).toBeInTheDocument();
  expect(screen.queryByText('Reciente')).not.toBeInTheDocument();
});
