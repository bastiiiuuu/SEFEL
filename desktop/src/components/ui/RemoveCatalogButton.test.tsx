import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { removeCatalogRecord } from '../../services/api';
import { RemoveCatalogButton } from './RemoveCatalogButton';

vi.mock('../../services/api', () => ({ removeCatalogRecord: vi.fn() }));
vi.mock('../../hooks/useToast', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }));

afterEach(() => { cleanup(); vi.clearAllMocks(); });

function show(disabled = false) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(<QueryClientProvider client={client}>
    <RemoveCatalogButton catalog="resources" id={7} name="Acero" disabled={disabled} />
  </QueryClientProvider>);
}

it('solicita confirmación y permite cancelar sin enviar cambios', () => {
  show();
  fireEvent.click(screen.getByRole('button', { name: 'Eliminar Acero' }));
  expect(screen.getByText(/si tiene dependencias|si las tiene/i)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
  expect(removeCatalogRecord).not.toHaveBeenCalled();
});

it('envía la operación solo tras confirmar y cierra el diálogo', async () => {
  vi.mocked(removeCatalogRecord).mockResolvedValue({ deleted: false, deactivated: true });
  show();
  fireEvent.click(screen.getByRole('button', { name: 'Eliminar Acero' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }));
  await waitFor(() => expect(removeCatalogRecord).toHaveBeenCalledWith('resources', 7));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('deshabilita la acción cuando el perfil no tiene permiso', () => {
  show(true);
  expect(screen.getByRole('button', { name: 'Eliminar Acero' })).toBeDisabled();
});
