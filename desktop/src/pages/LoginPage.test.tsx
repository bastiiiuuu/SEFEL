import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type * as Api from '../services/api';
import * as api from '../services/api';
import { LoginPage } from './LoginPage';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ login: vi.fn(), isLoading: false }) }));
vi.mock('@tauri-apps/api/core', () => ({ isTauri: () => false, invoke: vi.fn() }));
vi.mock('../services/api', async (original) => ({
  ...(await original<typeof Api>()),
  healthCheck: vi.fn(),
}));

beforeEach(() => {
  const values = new Map<string, string>();
  vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
  vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
  vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
  vi.mocked(api.healthCheck).mockImplementation(() => Promise.resolve({
    service: api.getApiBaseUrl(), version: '1.0', compatible: true,
  }));
});

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it('restablece y comprueba el servidor predeterminado sin conservar una preferencia', async () => {
  const view = render(<MemoryRouter><LoginPage /></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: /Configuración de Servidor Central/ }));
  const input = screen.getByLabelText('Dirección API HTTPS:');
  const defaultUrl = api.getApiBaseUrl();
  fireEvent.change(input, { target: { value: 'https://otro.example/v1' } });
  fireEvent.click(screen.getByRole('button', { name: 'Probar' }));
  await screen.findByText(/Conectado a https:\/\/otro.example\/v1/);
  expect(localStorage.getItem('sefel_api_base_url')).toBe('https://otro.example/v1');
  fireEvent.click(screen.getByRole('button', { name: 'Restablecer' }));
  await waitFor(() => expect(input).toHaveValue(defaultUrl));
  await screen.findByText(`Conectado a ${defaultUrl} (1.0) · Funciones sujetas a la versión instalada`);
  expect(localStorage.getItem('sefel_api_base_url')).toBeNull();
  view.unmount();
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: /Configuración de Servidor Central/ }));
  expect(screen.getByLabelText('Dirección API HTTPS:')).toHaveValue(defaultUrl);
});

it('muestra un aviso breve cuando la red falla y conserva el detalle en configuración', async () => {
  vi.mocked(api.healthCheck).mockRejectedValue(new Error('No se pudo conectar: detalle técnico de la red'));
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  expect(await screen.findByText('Sin conexión. Revisa tu red.')).toBeInTheDocument();
  expect(screen.queryByText('No se pudo conectar: detalle técnico de la red')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /Configuración de Servidor Central/ }));
  expect(screen.getByText('No se pudo conectar: detalle técnico de la red')).toBeInTheDocument();
});

it('distingue un servidor incompatible de un problema de red', async () => {
  vi.mocked(api.healthCheck).mockResolvedValue({ service: 'SEFEL', version: '1.0', compatible: false, message: 'Versión anterior' });
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  expect(await screen.findByText('Servidor incompatible. Revisa la configuración.')).toBeInTheDocument();
});

it('distingue una respuesta inválida de una caída de red', async () => {
  vi.mocked(api.healthCheck).mockRejectedValue(new api.APIError(0, 'Respuesta de estado inválida.', 'GET', 'INCOMPATIBLE'));
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  expect(await screen.findByText('Respuesta inesperada del servidor. Revisa la configuración.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /Configuración de Servidor Central/ }));
  expect(screen.getByText('Respuesta de estado inválida.')).toBeInTheDocument();
});

it('identifica un problema de seguridad del servidor', async () => {
  vi.mocked(api.healthCheck).mockRejectedValue(new api.APIError(0, 'Certificado inválido.', 'GET', 'CERTIFICATE'));
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  expect(await screen.findByText('No se pudo verificar la seguridad del servidor.')).toBeInTheDocument();
});

it('distingue un error del servidor de una caída de red', async () => {
  vi.mocked(api.healthCheck).mockRejectedValue(new api.APIError(503, 'Servicio temporalmente no disponible.', 'GET', 'SERVER_ERROR'));
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  expect(await screen.findByText('El servidor no pudo responder. Intenta nuevamente.')).toBeInTheDocument();
});
