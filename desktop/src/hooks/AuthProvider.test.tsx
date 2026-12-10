import { act, renderHook } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { ReactNode } from 'react';
import { AuthProvider } from './AuthProvider';
import { useAuth } from './useAuth';
import * as api from '../services/api';

describe('AuthProvider', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    api.setAuthToken(null);
  });

  function setup() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>
        <AuthProvider>{children}</AuthProvider>
      </QueryClientProvider>
    );
    vi.spyOn(api, 'login').mockResolvedValue({
      token: 'fixture',
      account: 'ensayo',
      expires_in: 1800,
    });
    vi.spyOn(api, 'logout').mockResolvedValue(undefined);
    return { ...renderHook(useAuth, { wrapper }), client };
  }

  it('limpia datos y sesión al expirar', async () => {
    vi.spyOn(api, 'getRole').mockResolvedValue('Cargo Mayor');
    const { result, client } = setup();
    await act(async () => {
      await result.current.login('ensayo', 'fixture');
    });
    client.setQueryData(['resources'], ['dato privado ficticio']);
    expect(result.current.isAuthenticated).toBe(true);
    act(() => {
      window.dispatchEvent(new Event('sefel-session-expired'));
    });
    expect(result.current.isAuthenticated).toBe(false);
    expect(client.getQueryData(['resources'])).toBeUndefined();
  });

  it('no asigna un rol por nombre si falla la consulta de permisos', async () => {
    vi.spyOn(api, 'getRole').mockRejectedValue(new Error('Sin respuesta'));
    const { result } = setup();
    await act(async () => {
      await expect(result.current.login('admin', 'fixture')).rejects.toThrow('Sin respuesta');
    });
    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.permissions.security).toBe(false);
    expect(api.getAuthToken()).toBeNull();
  });

  it('limpia caché al cerrar aunque falle la revocación remota', async () => {
    vi.spyOn(api, 'getRole').mockResolvedValue('Cargo Mayor');
    const { result, client } = setup();
    await act(async () => {
      await result.current.login('ensayo', 'fixture');
    });
    client.setQueryData(['resources'], ['fixture']);
    vi.mocked(api.logout).mockRejectedValue(new Error('Red interrumpida'));
    await act(async () => {
      await result.current.logout();
    });
    expect(result.current.isAuthenticated).toBe(false);
    expect(client.getQueryData(['resources'])).toBeUndefined();
  });

  it('conserva una sesión nueva cuando finaliza un cierre anterior', async () => {
    vi.spyOn(api, 'getRole').mockResolvedValue('Cargo Mayor');
    const { result, client } = setup();
    await act(async () => { await result.current.login('ensayo', 'fixture'); });
    let finish!: () => void;
    vi.mocked(api.logout).mockImplementation(() => new Promise<void>((resolve) => { finish = resolve; }));
    let pending!: Promise<void>;
    act(() => { pending = result.current.logout(); });
    act(() => { result.current.setAuth({ name: 'nueva', role: 'Cargo Mayor' }, 'token-nuevo'); });
    client.setQueryData(['resources'], ['datos nuevos']);
    await act(async () => { finish(); await pending; });
    expect(result.current.user?.name).toBe('nueva');
    expect(result.current.isLoading).toBe(false);
    expect(api.getAuthToken()).toBe('token-nuevo');
    expect(client.getQueryData(['resources'])).toEqual(['datos nuevos']);
  });

  it('impide iniciar otra sesión mientras se completa el cierre anterior', async () => {
    vi.spyOn(api, 'getRole').mockResolvedValue('Cargo Mayor');
    const { result } = setup();
    await act(async () => { await result.current.login('ensayo', 'fixture'); });
    let finish!: () => void;
    vi.mocked(api.logout).mockImplementation(() => new Promise<void>((resolve) => { finish = resolve; }));
    let pending!: Promise<void>;
    act(() => { pending = result.current.logout(); });
    await act(async () => { await expect(result.current.login('otra', 'fixture')).rejects.toThrow('Espere'); });
    expect(api.login).toHaveBeenCalledTimes(1);
    await act(async () => { finish(); await pending; });
    expect(result.current.isAuthenticated).toBe(false);
  });
});
