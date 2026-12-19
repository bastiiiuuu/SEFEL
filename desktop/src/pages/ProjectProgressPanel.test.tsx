import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Decimal } from 'decimal.js';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { addProjectProgress, getProjectProgress, getProjectProgressHistory } from '../services/api';
import { ProjectProgressPanel } from './ProjectProgressPanel';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'terrain' } }) }));
vi.mock('../services/api', async (original) => ({
  ...(await original<typeof api>()),
  getApiBaseUrl: () => 'https://sefel.invalid/v1',
  getProjectProgress: vi.fn(), getProjectProgressHistory: vi.fn(), addProjectProgress: vi.fn(),
}));
const result = { revision: '42', progress: { overall: null, lines: [{ line_id: 7, entry_id: null, code: 'P-1', name: 'Excavación', unit: 'm³', progress: null, observation: null, created_at: null }] } };
function openPanel(readOnly = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><ProjectProgressPanel projectId={3} readOnly={readOnly} /></QueryClientProvider>);
}
beforeEach(() => {
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
  vi.mocked(getProjectProgressHistory).mockResolvedValue([]);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.resetAllMocks(); });

it('no inventa un porcentaje y guarda solo una medición válida con revisión', async () => {
  vi.mocked(getProjectProgress).mockResolvedValueOnce(result).mockResolvedValueOnce(result).mockResolvedValue({ ...result, progress: { ...result.progress, lines: [{ ...result.progress.lines[0], entry_id: 9, progress: new Decimal('25.5') }] } });
  vi.mocked(addProjectProgress).mockResolvedValue(9);
  openPanel();
  expect(await screen.findByText(/Sin información suficiente/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Registrar avance de Excavación' }));
  const value = screen.getByLabelText('Avance de la partida (%)');
  fireEvent.change(value, { target: { value: '101' } });
  expect(screen.getByRole('button', { name: 'Guardar avance' })).toBeDisabled();
  fireEvent.change(value, { target: { value: '25,5' } });
  fireEvent.change(screen.getByLabelText('Observación opcional'), { target: { value: 'texto\u0000inválido' } });
  expect(screen.getByRole('button', { name: 'Guardar avance' })).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Observación opcional'), { target: { value: 'texto\u200binválido' } });
  expect(screen.getByRole('button', { name: 'Guardar avance' })).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Observación opcional'), { target: { value: 'Medición revisada' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  await waitFor(() => expect(addProjectProgress).toHaveBeenCalledExactlyOnceWith(3, 7, '25.5', 'Medición revisada', '42'));
  expect(await screen.findByText('Avance registrado.')).toBeInTheDocument();
});

it('impide registrar hasta revisar una respuesta incierta', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.mocked(addProjectProgress).mockRejectedValue(new Error('conexión interrumpida'));
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('envío sin confirmar');
  expect(screen.getByRole('button', { name: 'Ya revisé la partida' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar avance' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Ya revisé la partida' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Ya revisé la partida' }));
  expect(addProjectProgress).toHaveBeenCalledTimes(1);
});

it('mantiene el bloqueo si el avance recién enviado no aparece al actualizar', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.mocked(addProjectProgress).mockResolvedValue(9);
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByText(/No se pudo confirmar el registro/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar avance' })).toBeDisabled();
  expect(localStorage.getItem('sefel-progress-uncertain:https://sefel.invalid/v1:terrain:3')).toBe('1');
});

it('no envía avances si el marcador no queda guardado', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('sin almacenamiento'); });
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByText(/No se envió el avance/)).toBeInTheDocument();
  expect(addProjectProgress).not.toHaveBeenCalled();
});

it('bloquea el registro si no puede leer el estado de recuperación', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.spyOn(localStorage, 'getItem').mockImplementation(() => { throw new Error('sin acceso'); });
  openPanel();
  expect(await screen.findByText(/Hay un envío sin confirmar/)).toBeInTheDocument();
  expect(await screen.findByRole('button', { name: 'Registrar avance de Excavación' })).toBeDisabled();
});

it('mantiene el bloqueo si no puede guardar la confirmación de revisión', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.mocked(addProjectProgress).mockRejectedValue(new Error('respuesta perdida'));
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  await screen.findByText(/No se pudo confirmar el registro/);
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar avance' }));
  const confirm = await screen.findByRole('button', { name: 'Ya revisé la partida' });
  await waitFor(() => expect(confirm).toBeEnabled());
  vi.spyOn(localStorage, 'removeItem').mockImplementation(() => { throw new Error('sin acceso'); });
  fireEvent.click(confirm);
  expect(screen.getByText(/El bloqueo permanece activo/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar avance' })).toBeDisabled();
});

it('muestra el historial al revisar un envío incierto', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.mocked(getProjectProgressHistory).mockResolvedValue([{ id: 4, budget_line_id: 7, code: 'P-1', name: 'Excavación', progress: new Decimal('45'), observation: 'Medición anterior', created_at: '2026-12-13T00:00:00+00:00' }]);
  vi.mocked(addProjectProgress).mockRejectedValue(new Error('conexión interrumpida'));
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  await screen.findByRole('alert');
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar avance' }));
  expect(await screen.findByText('Medición anterior')).toBeInTheDocument();
  expect(screen.queryByText(/2026-12-13T00:00/)).not.toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole('button', { name: 'Ya revisé la partida' })).toBeEnabled());
});

it('conserva la edición y exige revisar un avance cambiado por otra sesión', async () => {
  vi.mocked(getProjectProgress).mockResolvedValueOnce(result).mockResolvedValue({
    revision: '43', progress: { ...result.progress, lines: [{ ...result.progress.lines[0], entry_id: 14, progress: new Decimal('30') }] },
  });
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByText(/Los datos cambiaron/)).toBeInTheDocument();
  expect(screen.getByLabelText('Avance de la partida (%)')).toHaveValue('50');
  expect(addProjectProgress).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Registrar avance de Excavación' }));
  expect(screen.getByLabelText('Avance de la partida (%)')).toHaveValue('50');
});

it('informa si no se obtuvo revisión antes de enviar', async () => {
  vi.mocked(getProjectProgress).mockResolvedValueOnce(result).mockResolvedValue({ ...result, revision: null });
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByText(/No se envió el avance/)).toBeInTheDocument();
  expect(addProjectProgress).not.toHaveBeenCalled();
  expect(screen.queryByText(/Hay un envío sin confirmar/)).not.toBeInTheDocument();
});

it('mantiene bloqueado el reenvío si no se puede consultar el historial', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  vi.mocked(getProjectProgressHistory).mockRejectedValue(new Error('sin conexión'));
  vi.mocked(addProjectProgress).mockRejectedValue(new Error('resultado incierto'));
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  await screen.findByText(/Hay un envío sin confirmar/);
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar avance' }));
  await screen.findByText('No se pudo actualizar el avance.');
  expect(screen.getByRole('button', { name: 'Ya revisé la partida' })).toBeDisabled();
  expect(addProjectProgress).toHaveBeenCalledTimes(1);
});

it('exige revisar cuando otra sesión cambia la revisión durante la edición', async () => {
  vi.mocked(getProjectProgress).mockResolvedValueOnce(result).mockResolvedValue({ ...result, revision: '43' });
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  expect(await screen.findByText(/Los datos cambiaron/)).toBeInTheDocument();
  expect(addProjectProgress).not.toHaveBeenCalled();
});

it('actualiza los datos sin borrar el formulario abierto', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue(result);
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  const calls = vi.mocked(getProjectProgress).mock.calls.length;
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 5200)); });
  expect(vi.mocked(getProjectProgress).mock.calls.length).toBeGreaterThan(calls);
  expect(screen.getByLabelText('Avance de la partida (%)')).toHaveValue('50');
}, 10000);

it('muestra datos reales y bloquea la edición en proyectos finalizados', async () => {
  vi.mocked(getProjectProgress).mockResolvedValue({ ...result, progress: { ...result.progress, overall: new Decimal('37.125') } });
  openPanel(true);
  expect(await screen.findByText('37,13 %')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /Registrar avance/ })).not.toBeInTheDocument();
});

it('oculta el avance anterior cuando falla la consulta y permite recuperarlo', async () => {
  vi.mocked(getProjectProgress).mockResolvedValueOnce(result).mockRejectedValueOnce(new Error('sin conexión')).mockResolvedValueOnce(result);
  openPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Registrar avance de Excavación' }));
  fireEvent.change(screen.getByLabelText('Avance de la partida (%)'), { target: { value: '50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar avance' }));
  const retry = await screen.findByRole('button', { name: 'Reintentar avance' });
  expect(screen.queryByText('P-1 · Excavación')).not.toBeInTheDocument();
  fireEvent.click(retry);
  expect(await screen.findByText('P-1 · Excavación')).toBeInTheDocument();
});
