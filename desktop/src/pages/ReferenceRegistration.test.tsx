import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type * as api from '../services/api';
import { APIError, getRevision, recordPriceReference } from '../services/api';
import { ReferenceRegistration } from './ReferenceRegistration';
vi.mock('../services/api', async original => ({ ...(await original<typeof api>()), getApiBaseUrl: () => 'https://sefel.invalid/v1', getRevision: vi.fn(), recordPriceReference: vi.fn() }));
beforeEach(() => { const values = new Map<string, string>(); vi.spyOn(localStorage, 'getItem').mockImplementation(key => values.get(key) ?? null); vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); }); vi.spyOn(localStorage, 'removeItem').mockImplementation(key => { values.delete(key); }); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
async function fill() {
  fireEvent.click(screen.getByRole('button', { name: 'Registrar referencia' }));
  await screen.findByLabelText('Fuente');
  for (const [name, value] of [['Fuente','Proveedor'], ['Identificador del producto','123'], ['SKU','456'], ['URL de Sodimac','https://www.sodimac.cl/producto'], ['Cantidad de presentación','25'], ['Unidad de presentación','kg'], ['Precio CLP','2590']]) fireEvent.change(screen.getByLabelText(name), { target: { value } });
}
it('usa la revisión explícita y actualiza la lista al guardar', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockResolvedValue({ id: 5 });
  const refresh = vi.fn().mockResolvedValue(true); render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  await screen.findByText('Referencia registrada.');
  expect(recordPriceReference).toHaveBeenCalledWith([8, 'Proveedor', '123', '456', 'https://www.sodimac.cl/producto', '25', 'kg', 2590], 42);
  expect(refresh).toHaveBeenCalledOnce();
});
it.each(['false', 'error'])('confirma el registro y advierte si falla la actualización del historial: %s', async mode => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockResolvedValue({ id: 5 });
  const refresh = mode === 'false' ? vi.fn().mockResolvedValue(false) : vi.fn().mockRejectedValue(new Error('conexión'));
  const view = render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Referencia registrada, pero no se pudo actualizar el historial');
  expect(screen.queryByText(/No se pudo confirmar el resultado/)).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Registrar referencia' })).not.toBeInTheDocument();
  view.unmount();
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  expect(screen.queryByRole('button', { name: 'Registrar referencia' })).not.toBeInTheDocument();
  expect(recordPriceReference).toHaveBeenCalledOnce();
});
it('bloquea el reintento tras respuesta incierta hasta consultar y revisar el historial', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockRejectedValue(new Error('conexión'));
  const refresh = vi.fn().mockResolvedValue(true); const view = render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  await screen.findByText(/No se pudo confirmar el resultado/); view.unmount();
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  expect(screen.queryByRole('button', { name: 'Registrar referencia' })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Consultar historial nuevamente' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmo que revisé el historial' })).toBeInTheDocument());
  fireEvent.click(screen.getByRole('button', { name: 'Confirmo que revisé el historial' }));
  expect(screen.getByRole('button', { name: 'Registrar referencia' })).toBeInTheDocument();
  expect(recordPriceReference).toHaveBeenCalledOnce();
});
it('mantiene la confirmación del guardado si falla la limpieza local', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockResolvedValue({ id: 5 });
  vi.spyOn(localStorage, 'removeItem').mockImplementation(() => { throw new Error('almacenamiento'); });
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={vi.fn().mockResolvedValue(true)} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Referencia registrada, pero no se pudo cerrar la protección local');
  expect(screen.queryByText(/No se pudo confirmar el resultado/)).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Registrar referencia' })).not.toBeInTheDocument();
  expect(recordPriceReference).toHaveBeenCalledOnce();
});
it('permite continuar tras recuperar y confirmar el historial de un registro ya confirmado', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockResolvedValue({ id: 5 });
  const refresh = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={refresh} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Referencia registrada');
  fireEvent.click(screen.getByRole('button', { name: 'Consultar historial nuevamente' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Confirmo que revisé el historial' }));
  expect(screen.getByRole('button', { name: 'Registrar referencia' })).toBeInTheDocument();
  expect(recordPriceReference).toHaveBeenCalledOnce();
});

it('rechaza un conflicto de revisión y exige comenzar de nuevo', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.mocked(recordPriceReference).mockRejectedValue(new APIError(409, 'conflicto'));
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={vi.fn().mockResolvedValue(true)} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  expect(await screen.findByText(/Los datos cambiaron/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Registrar referencia' })).toBeInTheDocument();
});
it('no envía cambios si no puede conservar la protección local', async () => {
  vi.mocked(getRevision).mockResolvedValue(42); vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('almacenamiento'); });
  render(<ReferenceRegistration account="manager" resourceId={8} refresh={vi.fn().mockResolvedValue(true)} />);
  await fill(); fireEvent.click(screen.getByRole('button', { name: 'Guardar referencia' }));
  expect(await screen.findByText(/No se envió la operación/)).toBeInTheDocument();
  expect(recordPriceReference).not.toHaveBeenCalled();
});
