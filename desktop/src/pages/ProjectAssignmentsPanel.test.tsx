import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { APIError, getProjectAssignments, setProjectAssignment } from '../services/api';
import { ProjectAssignmentsPanel } from './ProjectAssignmentsPanel';

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getProjectAssignments: vi.fn(),
  setProjectAssignment: vi.fn(),
}));

const worker = { worker_id: 12, first_name: 'Andrea', last_name: 'Soto', assigned: 0 } as const;

function openPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ProjectAssignmentsPanel projectId={4} />
    </QueryClientProvider>
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it('impide editar cuando la API no entrega revisión', async () => {
  vi.mocked(getProjectAssignments).mockResolvedValue({ revision: null, rows: [worker] });
  openPanel();

  const button = await screen.findByRole('button', { name: 'Asignar acceso a Andrea Soto' });
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(setProjectAssignment).not.toHaveBeenCalled();
});

it('recarga tras un conflicto y exige una nueva acción con la revisión actual', async () => {
  vi.mocked(getProjectAssignments)
    .mockResolvedValueOnce({ revision: '41', rows: [worker] })
    .mockResolvedValue({ revision: '42', rows: [{ ...worker, assigned: 1 }] });
  vi.mocked(setProjectAssignment)
    .mockRejectedValueOnce(new APIError(409, 'Conflicto'))
    .mockResolvedValue(true);
  openPanel();

  fireEvent.click(await screen.findByRole('button', { name: 'Asignar acceso a Andrea Soto' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Revisa la lista');
  expect(setProjectAssignment).toHaveBeenCalledExactlyOnceWith(4, 12, true, '41');

  const revoke = screen.getByRole('button', { name: 'Revocar acceso a Andrea Soto' });
  await waitFor(() => expect(revoke).toBeEnabled());
  fireEvent.click(revoke);
  await waitFor(() => expect(setProjectAssignment).toHaveBeenLastCalledWith(4, 12, false, '42'));
});
