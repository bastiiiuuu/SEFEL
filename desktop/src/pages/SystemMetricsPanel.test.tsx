import { focusManager, onlineManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { APIError, getSystemMetrics } from '../services/api';
import { SystemMetricsPanel } from './SystemMetricsPanel';

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getSystemMetrics: vi.fn(),
}));

afterEach(() => {
  cleanup();
  focusManager.setFocused(undefined);
  onlineManager.setOnline(true);
  vi.resetAllMocks();
});

it('distingue un respaldo visible de uno cuya recuperación se ha comprobado', async () => {
  vi.mocked(getSystemMetrics).mockResolvedValue({
    service: { status: 'available', version: '1', engine: 'mariadb' },
    database: { status: 'available', users: 1, locked_accounts: 0, pending_workers: 0, audit_revision: 1 },
    sessions: { status: 'available', active_sessions: 1, blocked_ips: 0 },
    backup: { status: 'available', modified_epoch: 1700000000, sha256_present: true },
    host_resources: { status: 'unavailable' },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><SystemMetricsPanel /></QueryClientProvider>);

  expect(await screen.findByText('Archivo de checksum')).toBeInTheDocument();
  expect(screen.getByText(/no verifica su integridad, el alcance del respaldo ni su/i)).toBeInTheDocument();
});

it('refresca métricas recientes al recuperar foco y conexión', async () => {
  vi.mocked(getSystemMetrics).mockResolvedValue({
    service: { status: 'unavailable' }, database: { status: 'unavailable' },
    sessions: { status: 'unavailable' }, backup: { status: 'unavailable' },
    host_resources: { status: 'unavailable' },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><SystemMetricsPanel /></QueryClientProvider>);
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(1));
  act(() => { focusManager.setFocused(false); focusManager.setFocused(true); });
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(2));
  act(() => { onlineManager.setOnline(false); onlineManager.setOnline(true); });
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(3));
});

it('detiene el sondeo cuando el servidor revoca el acceso', async () => {
  vi.mocked(getSystemMetrics).mockRejectedValue(new APIError(403, 'Acceso denegado'));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><SystemMetricsPanel /></QueryClientProvider>);
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron consultar');
  await new Promise((resolve) => setTimeout(resolve, 5500));
  expect(getSystemMetrics).toHaveBeenCalledTimes(1);
  vi.mocked(getSystemMetrics).mockResolvedValue({
    service: { status: 'unavailable' }, database: { status: 'unavailable' },
    sessions: { status: 'unavailable' }, backup: { status: 'unavailable' },
    host_resources: { status: 'unavailable' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar estado operativo' }));
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(3), { timeout: 7000 });
}, 15000);

it('no consulta periódicamente mientras la ventana está en segundo plano', async () => {
  vi.mocked(getSystemMetrics).mockResolvedValue({
    service: { status: 'unavailable' }, database: { status: 'unavailable' },
    sessions: { status: 'unavailable' }, backup: { status: 'unavailable' },
    host_resources: { status: 'unavailable' },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><SystemMetricsPanel /></QueryClientProvider>);
  await waitFor(() => expect(getSystemMetrics).toHaveBeenCalledTimes(1));
  act(() => focusManager.setFocused(false));
  await new Promise((resolve) => setTimeout(resolve, 5500));
  expect(getSystemMetrics).toHaveBeenCalledTimes(1);
}, 8000);
