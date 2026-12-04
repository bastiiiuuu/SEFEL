import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  getAuthToken,
  getResources,
  saveBudget,
  setAuthToken,
  setRevision,
  getCurrentRevision,
} from './api';

describe('sesión expirada', () => {
  afterEach(() => {
    setAuthToken(null);
    vi.restoreAllMocks();
  });
  it('solo marca las escrituras explícitas y conserva If-Match', async () => {
    const fetch = vi
      .spyOn(window, 'fetch')
      .mockImplementation(() => Promise.resolve(Response.json(1)));
    setAuthToken('token-ficticio');
    await getResources();
    await saveBudget('', '2026-12-03', 'Obra ficticia', '', 7, undefined, { ifMatch: '18' });
    expect(
      fetch.mock.calls.map(([, init]) => ({
        method: (JSON.parse(String(init?.body)) as { method: string }).method,
        activity: new Headers(init?.headers).get('X-SEFEL-User-Activity'),
        revision: new Headers(init?.headers).get('If-Match'),
      }))
    ).toEqual([
      { method: 'resources', activity: null, revision: null },
      { method: 'save_budget', activity: '1', revision: '18' },
    ]);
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
