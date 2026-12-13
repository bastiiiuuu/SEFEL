import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type * as api from '../../services/api';
import { globalSearch } from '../../services/api';
import { GlobalSearch } from './GlobalSearch';

vi.mock('../../services/api', async (original) => ({ ...(await original<typeof api>()), globalSearch: vi.fn() }));
function Destination() {
  const location = useLocation();
  return <output>{`${location.pathname}:${JSON.stringify(location.state)}`}</output>;
}
function open() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={['/dashboard']}><GlobalSearch /><Routes><Route path="*" element={<Destination />} /></Routes></MemoryRouter></QueryClientProvider>);
}
beforeEach(() => { vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() } as unknown as MediaQueryList); });
afterEach(() => { cleanup(); vi.resetAllMocks(); vi.restoreAllMocks(); });

it('abre con teclado, consulta y dirige al resultado autorizado', async () => {
  vi.mocked(globalSearch).mockResolvedValue([{ kind: 'resource', id: 4, code: 'REC-000004', name: 'Cemento' }]);
  open();
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true });
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Cemento' } });
  fireEvent.click(await screen.findByRole('button', { name: /Recurso.*Cemento/ }));
  expect(await screen.findByText('/resources:{"search":"REC-000004"}')).toBeInTheDocument();
  expect(globalSearch).toHaveBeenCalledWith('Cemento');
});

it('permite buscar nuevamente dentro del mismo módulo', async () => {
  vi.mocked(globalSearch).mockResolvedValue([{ kind: 'resource', id: 4, code: 'REC-000004', name: 'Cemento' }]);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={['/resources']}><GlobalSearch /><Routes><Route path="*" element={<Destination />} /></Routes></MemoryRouter></QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Cemento' } });
  fireEvent.click(await screen.findByRole('button', { name: /Recurso.*Cemento/ }));
  expect(await screen.findByText('/resources:{"search":"REC-000004"}')).toBeInTheDocument();
});

it('no consulta textos cortos ni conserva resultados de otra búsqueda', async () => {
  vi.mocked(globalSearch).mockResolvedValue([{ kind: 'project', id: 1, code: 'OBR-000001', name: 'Obra Norte' }]);
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  const input = screen.getByLabelText('Buscar por nombre o código');
  fireEvent.change(input, { target: { value: 'O' } });
  await new Promise(resolve => setTimeout(resolve, 300));
  expect(globalSearch).not.toHaveBeenCalled();
  fireEvent.change(input, { target: { value: 'Obra' } });
  expect(await screen.findByText('Obra Norte')).toBeInTheDocument();
  fireEvent.change(input, { target: { value: 'Otra' } });
  expect(screen.queryByText('Obra Norte')).not.toBeInTheDocument();
});

it('selecciona el tipo correcto de contacto', async () => {
  vi.mocked(globalSearch).mockResolvedValue([{ kind: 'contact', id: 9, code: 'PRO-9', name: 'Proveedor Sur', contact_kind: 'Proveedor' }]);
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Proveedor' } });
  fireEvent.click(await screen.findByRole('button', { name: /Contacto.*Proveedor Sur/ }));
  expect(await screen.findByText('/contacts:{"search":"PRO-9","contactKind":"Proveedor"}')).toBeInTheDocument();
});

it('presenta nombres como texto y no ejecuta etiquetas', async () => {
  vi.mocked(globalSearch).mockResolvedValue([{ kind: 'resource', id: 5, code: 'REC-5', name: '<script>alert(1)</script>' }]);
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'script' } });
  expect(await screen.findByText('<script>alert(1)</script>')).toBeInTheDocument();
  expect(document.querySelector('dialog script')).toBeNull();
});

it('no muestra resultados anteriores al volver a abrir la búsqueda', async () => {
  let rejectLater: (error: Error) => void = () => undefined;
  vi.mocked(globalSearch).mockResolvedValueOnce([{ kind: 'project', id: 2, code: 'OBR-2', name: 'Obra Norte' }])
    .mockImplementationOnce(() => new Promise((_, reject) => { rejectLater = reject; }));
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Obra' } });
  expect(await screen.findByText('Obra Norte')).toBeInTheDocument();
  fireEvent.keyDown(document, { key: 'Escape' });
  await waitFor(() => expect(screen.queryByText('Obra Norte')).not.toBeInTheDocument());
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Obra' } });
  await waitFor(() => expect(globalSearch).toHaveBeenCalledTimes(2));
  expect(screen.queryByText('Obra Norte')).not.toBeInTheDocument();
  rejectLater(new Error('permiso revocado'));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo completar la búsqueda.');
});

it('notifica el fallo sin mostrar resultados antiguos', async () => {
  vi.mocked(globalSearch).mockRejectedValue(new Error('Acceso denegado'));
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Buscar en SEFEL' }));
  fireEvent.change(screen.getByLabelText('Buscar por nombre o código'), { target: { value: 'Obra' } });
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo completar la búsqueda.');
  await waitFor(() => expect(screen.queryByLabelText('Resultados de búsqueda')).not.toBeInTheDocument());
});
