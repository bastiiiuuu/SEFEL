import { afterEach, describe, expect, it, vi } from 'vitest';
import { getAuthToken, getResources, setAuthToken, setRevision, getCurrentRevision } from './api';

describe('sesión expirada', () => {
  afterEach(() => {
    setAuthToken(null);
    vi.restoreAllMocks();
  });
  it('descarta el token y la revisión cuando la API devuelve 401', async () => {
    const expired = vi.fn();
    const persist = vi.spyOn(localStorage, 'setItem');
    window.addEventListener('sefel-session-expired', expired);
    vi.spyOn(window, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Vencida' }), { status: 401 })
    );
    setAuthToken('token-ficticio');
    setRevision(17);
    await expect(getResources()).rejects.toMatchObject({ status: 401 });
    expect(getAuthToken()).toBeNull();
    expect(getCurrentRevision()).toBeNull();
    expect(expired).toHaveBeenCalledOnce();
    expect(persist).not.toHaveBeenCalledWith('sefel_token', 'token-ficticio');
    window.removeEventListener('sefel-session-expired', expired);
  });
});
