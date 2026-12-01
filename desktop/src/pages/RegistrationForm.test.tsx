import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, test, vi } from 'vitest';
import { registerWorker } from '../services/api';
import { RegistrationForm } from './RegistrationForm';

vi.mock('../services/api', () => ({ registerWorker: vi.fn() }));

test('requiere guion y envía el RUT válido con puntos al registrar', async () => {
  const register = vi.mocked(registerWorker);
  register.mockResolvedValue({ message: 'Datos recibidos.' });
  render(<RegistrationForm capsLock={null} numLock={null} onBack={() => undefined} />);
  const fill = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label, { exact: true }), { target: { value } });
  fill('Nombres', 'Ana María');
  fill('Apellidos', 'Muñoz');
  fill('RUT', '222171652');
  fill('Correo', 'ana@example.cl');
  fill('Contraseña', 'clave-ficticia-trabajador');
  fill('Confirmar contraseña', 'clave-ficticia-trabajador');

  const submit = screen.getByRole('button', { name: 'Enviar solicitud' });
  fireEvent.click(submit);
  expect(screen.getByRole('alert').textContent).toContain('guion');
  expect(register).not.toHaveBeenCalled();

  fill('RUT', '22217165-2');
  fireEvent.click(submit);
  await waitFor(() => expect(register).toHaveBeenCalledWith(expect.objectContaining({
    rut: '22.217.165-2',
    email: 'ana@example.cl',
  })));
  expect((await screen.findByRole('status')).textContent).toContain('Datos recibidos.');
});
