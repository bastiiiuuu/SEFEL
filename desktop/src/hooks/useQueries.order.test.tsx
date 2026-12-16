import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, it, vi } from 'vitest';
import type { ReactNode } from 'react';
import * as api from '../services/api';
import { useResources } from './useQueries';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof api>('../services/api');
  return { ...actual, getResources: vi.fn() };
});

it('mantiene los filtros y muestra primero los recursos más recientes sin modificar la respuesta original', async () => {
  const records = [
    { id: 1, code: 'REC-1', name: 'Arena', category: 'Material', unit: 'kg', price: '1', active: 1 },
    { id: 3, code: 'REC-3', name: 'Arena fina', category: 'Material', unit: 'kg', price: '2', active: 1 },
  ] as Awaited<ReturnType<typeof api.getResources>>;
  vi.mocked(api.getResources).mockResolvedValue(records);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  const { result } = renderHook(() => useResources('Arena', 'Material'), { wrapper });
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(api.getResources).toHaveBeenCalledWith('Arena', 'Material');
  expect(result.current.data?.map((row) => row.id)).toEqual([3, 1]);
  expect(records.map((row) => row.id)).toEqual([1, 3]);
});
