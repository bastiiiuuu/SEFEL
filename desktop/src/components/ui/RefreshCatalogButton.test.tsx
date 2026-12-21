import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { useToastStore } from '../../hooks/useToast';
import { RefreshCatalogButton } from './RefreshCatalogButton';
import { APIError } from '../../services/api';

beforeEach(() => useToastStore.setState({ toasts: [] }));

it('consulta nuevamente el listado activo y conserva el formulario local', async () => {
  const load = vi.fn().mockResolvedValueOnce('Anterior').mockResolvedValueOnce('Actualizado');
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Screen() {
    const result = useQuery({ queryKey: ['resources', 'Material'], queryFn: load });
    return <><input aria-label="Edición local" defaultValue="Sin guardar" /><span>{result.data}</span><RefreshCatalogButton queryKey="resources" /></>;
  }
  render(<QueryClientProvider client={client}><Screen /></QueryClientProvider>);
  expect(await screen.findByText('Anterior')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }));
  expect(await screen.findByText('Actualizado')).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>('Edición local').value).toBe('Sin guardar');
  expect(load).toHaveBeenCalledTimes(2);
});

it('informa una actualización fallida sin afirmar éxito', async () => {
  const load = vi.fn().mockResolvedValueOnce('Anterior').mockRejectedValueOnce(new Error('Sin conexión'));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Screen() {
    useQuery({ queryKey: ['projects'], queryFn: load });
    return <RefreshCatalogButton queryKey="projects" />;
  }
  render(<QueryClientProvider client={client}><Screen /></QueryClientProvider>);
  await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }));
  await waitFor(() => expect(useToastStore.getState().toasts.some((toast) => toast.type === 'error')).toBe(true));
  expect(useToastStore.getState().toasts.some((toast) => toast.type === 'success')).toBe(false);
});

it('distingue un servicio no disponible de una falla de conexión', async () => {
  const load = vi.fn().mockResolvedValueOnce('Anterior').mockRejectedValueOnce(new APIError(503, 'Mantenimiento'));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Screen() {
    useQuery({ queryKey: ['projects'], queryFn: load });
    return <RefreshCatalogButton queryKey="projects" />;
  }
  render(<QueryClientProvider client={client}><Screen /></QueryClientProvider>);
  await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }));
  await waitFor(() => expect(useToastStore.getState().toasts.some((toast) => toast.message.includes('servicio no está disponible'))).toBe(true));
});
