import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import * as api from '../../services/api';
import { DeleteDraftBudgetButton } from './DeleteDraftBudgetButton';

vi.mock('../../services/api', () => ({ getDraftDeletionPreview: vi.fn(), deleteDraftBudget: vi.fn() }));
vi.mock('../../hooks/useToast', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }));

afterEach(() => { cleanup(); vi.clearAllMocks(); });

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><DeleteDraftBudgetButton id={4} code="P-4" /></QueryClientProvider>);
}

it('captura la revisión al mostrar el presupuesto y solo elimina al confirmar', async () => {
  vi.mocked(api.getDraftDeletionPreview).mockResolvedValue({
    budget: { id: 4, code: 'P-4', date: '2026-12-18', project: 'Obra', client: 'Cliente',
      status: 'En elaboración', issued_at: null, client_id: null, client_snapshot: {} }, revision: '12',
  });
  vi.mocked(api.deleteDraftBudget).mockResolvedValue({ deleted: true });
  show();
  fireEvent.click(screen.getByRole('button', { name: 'Eliminar borrador P-4' }));
  expect(await screen.findByText('P-4 · Obra')).toBeVisible();
  expect(api.deleteDraftBudget).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }));
  await waitFor(() => expect(api.deleteDraftBudget).toHaveBeenCalledWith(4, '12'));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('no ofrece confirmación si el presupuesto fue emitido mientras se actualizaba la lista', async () => {
  vi.mocked(api.getDraftDeletionPreview).mockResolvedValue({
    budget: { id: 4, code: 'P-4', date: '2026-12-18', project: 'Obra', client: 'Cliente',
      status: 'Emitido', issued_at: '2026-12-18', client_id: null, client_snapshot: {} }, revision: '13',
  });
  show();
  fireEvent.click(screen.getByRole('button', { name: 'Eliminar borrador P-4' }));
  await waitFor(() => expect(api.getDraftDeletionPreview).toHaveBeenCalledWith(4));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(api.deleteDraftBudget).not.toHaveBeenCalled();
});
