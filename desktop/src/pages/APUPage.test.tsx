import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, it, vi } from 'vitest';
import { APUPage } from './APUPage';
import * as api from '../services/api';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ permissions: { catalog: true } }) }));
vi.mock('../components/charts/GlassChart', () => ({ GlassChart: () => null }));
vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof api>('../services/api');
  return { ...actual, getAPUs: vi.fn(), getAPUBreakdown: vi.fn(), getAPUTemplateCost: vi.fn(), getResources: vi.fn(), saveAPU: vi.fn() };
});

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.getResources).mockResolvedValue([]);
  vi.mocked(api.getAPUBreakdown).mockResolvedValue([]);
  vi.mocked(api.getAPUTemplateCost).mockResolvedValue('0' as never);
});

it('selecciona el APU recién creado cuando el catálogo termina de actualizarse', async () => {
  let rows = [{ id: 1, code: 'APU-1', name: 'Análisis anterior', unit: 'm', active: 1 as const }];
  vi.mocked(api.getAPUs).mockImplementation(() => Promise.resolve(rows));
  vi.mocked(api.saveAPU).mockImplementation(() => {
    rows = [...rows, { id: 2, code: 'APU-2', name: 'Análisis reciente', unit: 'm', active: 1 }];
    return Promise.resolve(2);
  });
  render(<MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><APUPage /></QueryClientProvider></MemoryRouter>);
  await screen.findAllByText('Análisis anterior');
  fireEvent.click(screen.getByRole('button', { name: /nuevo apu/i }));
  fireEvent.change(screen.getByLabelText(/nombre descriptivo del apu/i), { target: { value: 'Análisis reciente' } });
  fireEvent.change(screen.getByLabelText(/unidad de medida/i), { target: { value: 'm' } });
  fireEvent.click(screen.getByRole('button', { name: /crear apu/i }));
  await waitFor(() => expect(api.getAPUBreakdown).toHaveBeenCalledWith(2));
  expect(screen.getAllByText('Análisis reciente').length).toBeGreaterThan(0);
});

it('ignora un segundo envío mientras se guarda el APU', async () => {
  vi.mocked(api.getAPUs).mockResolvedValue([]);
  let finish: (id: number) => void = () => {};
  vi.mocked(api.saveAPU).mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  render(<MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><APUPage /></QueryClientProvider></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: /nuevo apu/i }));
  fireEvent.change(screen.getByLabelText(/nombre descriptivo del apu/i), { target: { value: 'Análisis nuevo' } });
  fireEvent.change(screen.getByLabelText(/unidad de medida/i), { target: { value: 'm' } });
  const form = screen.getByRole('button', { name: /crear apu/i }).closest('form');
  expect(form).not.toBeNull();
  fireEvent.submit(form);
  fireEvent.submit(form);
  await waitFor(() => expect(api.saveAPU).toHaveBeenCalledTimes(1));
  finish(2);
});

it('muestra fallos del detalle sin presentar un costo cero y permite reintentar', async () => {
  vi.mocked(api.getAPUs).mockResolvedValue([{ id: 1, code: 'APU-1', name: 'Análisis', unit: 'm', active: 1 }]);
  vi.mocked(api.getAPUBreakdown).mockRejectedValueOnce(new api.APIError(503, 'Mantenimiento'));
  vi.mocked(api.getAPUTemplateCost).mockRejectedValueOnce(new api.APIError(503, 'Mantenimiento')).mockResolvedValue('2500' as never);
  render(<MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><APUPage /></QueryClientProvider></MemoryRouter>);
  expect(await screen.findByText(/no se pudo cargar el costo unitario/i)).toBeInTheDocument();
  expect(screen.getByText('No disponible')).toBeInTheDocument();
  expect(screen.queryByText(/este apu aún no tiene recursos/i)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /reintentar/i }));
  await waitFor(() => expect(screen.queryByText('No disponible')).not.toBeInTheDocument());
  expect(await screen.findByText(/este apu aún no tiene recursos/i)).toBeInTheDocument();
});
