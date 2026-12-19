import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { addProjectLogEntry, getProjectLog } from '../services/api';
import { ProjectLogPanel } from './ProjectLogPanel';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'terreno' } }) }));
vi.mock('../services/api', () => ({ getApiBaseUrl: () => 'https://sefel.invalid/v1', getProjectLog: vi.fn(), addProjectLogEntry: vi.fn() }));
beforeEach(() => {
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.resetAllMocks(); });

function open() {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ProjectLogPanel projectId={3} readOnly={false} /></QueryClientProvider>);
}

it('mantiene bloqueado el envío si falla la consulta posterior al registro', async () => {
  vi.mocked(getProjectLog).mockResolvedValueOnce({ rows: [], revision: '1' }).mockResolvedValueOnce({ rows: [], revision: '1' }).mockRejectedValueOnce(new Error('sin conexión'));
  vi.mocked(addProjectLogEntry).mockResolvedValueOnce(1);
  open();
  await screen.findByText('No hay observaciones registradas.');
  fireEvent.change(screen.getByLabelText('Nueva observación'), { target: { value: 'Visita de obra' } });
  fireEvent.click(screen.getByRole('button', { name: 'Registrar observación' }));
  expect(await screen.findByText(/Hay un envío sin confirmar/)).toBeInTheDocument();
  await waitFor(() => expect(screen.getByText(/No se pudo confirmar el registro/)).toBeInTheDocument());
  expect(screen.getByRole('button', { name: 'Registrar observación' })).toBeDisabled();
  expect(localStorage.getItem('sefel-log-uncertain:https://sefel.invalid/v1:terreno:3')).toBe('1');
});

it('no envía si no puede conservar el marcador de recuperación', async () => {
  vi.mocked(getProjectLog).mockResolvedValue({ rows: [], revision: '1' });
  vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('sin espacio'); });
  open();
  await screen.findByText('No hay observaciones registradas.');
  fireEvent.change(screen.getByLabelText('Nueva observación'), { target: { value: 'Visita de obra' } });
  fireEvent.click(screen.getByRole('button', { name: 'Registrar observación' }));
  expect(await screen.findByText(/No se envió la observación/)).toBeInTheDocument();
  expect(addProjectLogEntry).not.toHaveBeenCalled();
});

it('mantiene la bitácora bloqueada si no puede leer el estado de recuperación', async () => {
  vi.mocked(getProjectLog).mockResolvedValue({ rows: [], revision: '1' });
  vi.spyOn(localStorage, 'getItem').mockImplementation(() => { throw new Error('sin acceso'); });
  open();
  expect(await screen.findByText(/Hay un envío sin confirmar/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Registrar observación' })).toBeDisabled();
});

it('conserva el bloqueo si la actualización no contiene la observación confirmada', async () => {
  vi.mocked(getProjectLog).mockResolvedValue({ rows: [], revision: '1' });
  vi.mocked(addProjectLogEntry).mockResolvedValueOnce(7);
  open();
  await screen.findByText('No hay observaciones registradas.');
  fireEvent.change(screen.getByLabelText('Nueva observación'), { target: { value: 'Visita de obra' } });
  fireEvent.click(screen.getByRole('button', { name: 'Registrar observación' }));
  expect(await screen.findByText(/No se pudo confirmar el registro/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Registrar observación' })).toBeDisabled();
  expect(localStorage.getItem('sefel-log-uncertain:https://sefel.invalid/v1:terreno:3')).toBe('1');
});

it('conserva el bloqueo si no puede confirmar la revisión local', async () => {
  vi.mocked(getProjectLog).mockResolvedValue({ rows: [], revision: '1' });
  vi.mocked(addProjectLogEntry).mockRejectedValueOnce(new Error('respuesta perdida'));
  open();
  await screen.findByText('No hay observaciones registradas.');
  fireEvent.change(screen.getByLabelText('Nueva observación'), { target: { value: 'Visita de obra' } });
  fireEvent.click(screen.getByRole('button', { name: 'Registrar observación' }));
  await screen.findByText(/No se pudo confirmar el registro/);
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar bitácora' }));
  await screen.findByText(/Revisa si la observación aparece/);
  vi.spyOn(localStorage, 'removeItem').mockImplementation(() => { throw new Error('sin acceso'); });
  fireEvent.click(screen.getByRole('button', { name: 'Ya revisé la lista' }));
  expect(screen.getByText(/El bloqueo permanece activo/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Registrar observación' })).toBeDisabled();
});
