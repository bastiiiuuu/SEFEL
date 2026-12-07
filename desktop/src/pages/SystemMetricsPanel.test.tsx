import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { getSystemMetrics } from '../services/api';
import { SystemMetricsPanel } from './SystemMetricsPanel';

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getSystemMetrics: vi.fn(),
}));

afterEach(() => {
  cleanup();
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
