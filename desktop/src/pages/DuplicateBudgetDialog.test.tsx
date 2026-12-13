import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { APIError, createBudgetRevision, duplicateBudget, getApiBaseUrl, getBudgetSummaries, getRevision } from '../services/api';
import { DuplicateBudgetDialog } from './DuplicateBudgetDialog';

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  duplicateBudget: vi.fn(),
  createBudgetRevision: vi.fn(),
  getBudgetSummaries: vi.fn(),
  getRevision: vi.fn(),
}));
const identity = vi.hoisted(() => ({ name: 'auditoria' }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: identity.name } }) }));

beforeEach(() => {
  identity.name = 'auditoria';
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  localStorage.clear();
});

async function openDialog() {
  vi.mocked(getBudgetSummaries).mockResolvedValue([]);
  vi.mocked(getRevision).mockResolvedValue(12);
  const created = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <DuplicateBudgetDialog sourceId={3} sourceCode="PRE-3" onCreated={created} />
    </QueryClientProvider>
  );
  fireEvent.click(screen.getByRole('button', { name: 'Duplicar presupuesto' }));
  const date = await screen.findByLabelText('Fecha del nuevo presupuesto');
  await waitFor(() => expect(date).toBeEnabled());
  fireEvent.change(date, { target: { value: '2026-12-07' } });
  await waitFor(() => expect(screen.getByRole('button', { name: 'Crear copia' })).toBeEnabled());
  return created;
}

it('envía la fecha y la revisión obtenida al abrir y abre el borrador devuelto', async () => {
  vi.mocked(duplicateBudget).mockResolvedValue(8);
  const created = await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  await waitFor(() => expect(created).toHaveBeenCalledWith(8));
  expect(duplicateBudget).toHaveBeenCalledExactlyOnceWith(3, '2026-12-07', 12);
});

it('bloquea el reintento tras una respuesta incierta hasta consultar y revisar la lista', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(
    new APIError(0, 'sin conexión', 'POST', 'CONNECTION')
  );
  await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('podría haberse creado');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
  vi.mocked(getBudgetSummaries).mockResolvedValueOnce([
    {
      id: 8,
      code: 'PRE-8',
      project: 'Obra',
      client: 'Cliente',
      date: '2026-12-07',
      status: 'En elaboración',
      total: '0',
    },
  ]);
  fireEvent.click(screen.getByRole('button', { name: 'Consultar presupuestos nuevos' }));
  expect(await screen.findByText('PRE-8 · Obra · 2026-12-07')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Ya revisé la lista' }));
  expect(duplicateBudget).toHaveBeenCalledTimes(1);
});

it('exige volver a abrir tras un conflicto 409', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(new APIError(409, 'conflicto'));
  await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('vuelva');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
});

it('bloquea la duplicación ante un HTTP 425 de resultado incierto', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(new APIError(425, 'Pendiente'));
  await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('podría haberse creado');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
  expect(duplicateBudget).toHaveBeenCalledTimes(1);
});

it('conserva el bloqueo al desmontar y volver a abrir el diálogo', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(new APIError(425, 'Pendiente'));
  await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('podría haberse creado');
  cleanup();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><DuplicateBudgetDialog sourceId={3} sourceCode="PRE-3" onCreated={vi.fn()} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Duplicar presupuesto' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('resultado anterior');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
  expect(duplicateBudget).toHaveBeenCalledTimes(1);
});

it('no envía la duplicación si no puede guardar el marcador', async () => {
  await openDialog();
  vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('sin almacenamiento'); });
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se envió la duplicación');
  expect(duplicateBudget).not.toHaveBeenCalled();
});

it('mantiene bloqueada la operación cuando el marcador guardado está dañado', async () => {
  const key = `sefel_duplicate_pending_${encodeURIComponent(getApiBaseUrl())}_auditoria_3`;
  localStorage.setItem(key, '{');
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><DuplicateBudgetDialog sourceId={3} sourceCode="PRE-3" onCreated={vi.fn()} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Duplicar presupuesto' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo recuperar');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
  expect(duplicateBudget).not.toHaveBeenCalled();
});

it('no reutiliza un marcador de otra cuenta', async () => {
  const key = `sefel_duplicate_pending_${encodeURIComponent(getApiBaseUrl())}_otra-cuenta_3`;
  localStorage.setItem(key, '[42]');
  await openDialog();
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeEnabled();
  expect(localStorage.getItem(key)).toBe('[42]');
});

it('muestra el rechazo de catálogo sin afirmar que se creó una copia', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(new APIError(422, 'La partida ya no está activa.'));
  const created = await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('La partida ya no está activa.');
  expect(created).not.toHaveBeenCalled();
});

it('explica la incompatibilidad y bloquea el reintento cuando el servidor no ofrece el método', async () => {
  vi.mocked(duplicateBudget).mockRejectedValue(new APIError(404, 'Operación no disponible.'));
  const created = await openDialog();
  fireEvent.click(screen.getByRole('button', { name: 'Crear copia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('El servidor no ofrece la duplicación');
  expect(screen.getByRole('button', { name: 'Crear copia' })).toBeDisabled();
  expect(created).not.toHaveBeenCalled();
});

it('crea una revisión con los precios del documento emitido', async () => {
  vi.mocked(getBudgetSummaries).mockResolvedValue([]);
  vi.mocked(getRevision).mockResolvedValue(12);
  vi.mocked(createBudgetRevision).mockResolvedValue(9);
  const created = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><DuplicateBudgetDialog mode="revision" sourceId={3} sourceCode="PRE-3" onCreated={created} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Crear revisión' }));
  expect(await screen.findByText(/precios y composiciones del documento emitido/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Fecha del nuevo presupuesto'), { target: { value:'2026-12-07' } });
  const submit = screen.getByRole('button', { name:'Crear revisión' });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  await waitFor(() => expect(created).toHaveBeenCalledWith(9));
  expect(createBudgetRevision).toHaveBeenCalledExactlyOnceWith(3, '2026-12-07', 12);
  expect(duplicateBudget).not.toHaveBeenCalled();
});

it('bloquea la revision incierta al reabrir y separa el marcador', async () => {
  vi.mocked(getBudgetSummaries).mockResolvedValue([]);
  vi.mocked(getRevision).mockResolvedValue(12);
  vi.mocked(createBudgetRevision).mockRejectedValue(new APIError(425, 'Pendiente'));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const dialog = () => <QueryClientProvider client={client}><DuplicateBudgetDialog mode="revision" sourceId={3} sourceCode="PRE-3" onCreated={vi.fn()} /></QueryClientProvider>;
  render(dialog());
  fireEvent.click(screen.getByRole('button', { name: 'Crear revisión' }));
  const date = await screen.findByLabelText('Fecha del nuevo presupuesto');
  fireEvent.change(date, { target: { value: '2026-12-07' } });
  const submit = screen.getByRole('button', { name:'Crear revisión' });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  expect(await screen.findByRole('alert')).toHaveTextContent('podría haberse creado');
  expect(createBudgetRevision).toHaveBeenCalledTimes(1);
  expect(localStorage.getItem(`sefel_revision_pending_${encodeURIComponent(getApiBaseUrl())}_auditoria_3`)).not.toBeNull();
  expect(localStorage.getItem(`sefel_duplicate_pending_${encodeURIComponent(getApiBaseUrl())}_auditoria_3`)).toBeNull();
  cleanup();
  render(dialog());
  fireEvent.click(screen.getByRole('button', { name:'Crear revisión' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('resultado anterior');
  expect(screen.getByRole('button', { name:'Crear revisión' })).toBeDisabled();
  expect(createBudgetRevision).toHaveBeenCalledTimes(1);
});

it('ante revision obsoleta no crea un segundo borrador', async () => {
  vi.mocked(getBudgetSummaries).mockResolvedValue([]);
  vi.mocked(getRevision).mockResolvedValue(12);
  vi.mocked(createBudgetRevision).mockRejectedValue(new APIError(409, 'Conflicto'));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><DuplicateBudgetDialog mode="revision" sourceId={3} sourceCode="PRE-3" onCreated={vi.fn()} /></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name:'Crear revisión' }));
  const date = await screen.findByLabelText('Fecha del nuevo presupuesto');
  fireEvent.change(date, { target: { value:'2026-12-07' } });
  const submit = screen.getByRole('button', { name:'Crear revisión' });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  expect(await screen.findByRole('alert')).toHaveTextContent('vuelva a abrir');
  expect(submit).toBeDisabled();
  expect(createBudgetRevision).toHaveBeenCalledTimes(1);
});
