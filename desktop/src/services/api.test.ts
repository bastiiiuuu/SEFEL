import { afterEach, describe, it, expect, vi } from 'vitest';
import { Decimal } from 'decimal.js';
import { toWire, APIError, getAuthToken, getCurrentRevision, getResources, logout, requireFinancialIdempotency, addExpense, normalizeApiUrl, parseHealthResponse, setAuthToken, setRevision, testCompatibility } from './api';

afterEach(() => { vi.restoreAllMocks(); setAuthToken(null); });

describe('API Service', () => {
  it('converts Decimal to wire format', () => {
    const dec = new Decimal('12345.67');
    const wire = toWire(dec);
    expect(wire).toEqual({ $decimal: '12345.67' });
  });

  it('converts Uint8Array to wire bytes format', () => {
    const bytes = new Uint8Array([72, 101, 108, 108, 111]);
    const wire = toWire(bytes);
    expect(wire).toEqual({ $bytes: btoa('Hello') });
  });

  it('creates APIError with proper properties', () => {
    const err = new APIError(404, 'Recurso no encontrado', 'GET');
    expect(err.name).toBe('APIError');
    expect(err.status).toBe(404);
    expect(err.message).toBe('Recurso no encontrado');
    expect(err.method).toBe('GET');
  });
});

describe('Central server validation', () => {
  it('bloquea altas si el servidor no acredita idempotencia', async () => {
    vi.spyOn(window, 'fetch').mockResolvedValue(new Response(JSON.stringify({ detail: 'Operación no disponible.' }), { status: 404 }));
    await expect(requireFinancialIdempotency()).rejects.toMatchObject({ code: 'INCOMPATIBLE' });
  });
  it('envía la clave de idempotencia y la revisión para gastos', async () => {
    const fetchMock = vi.spyOn(window, 'fetch').mockResolvedValue(new Response('7', { status: 200, headers: { 'X-SEFEL-Revision': '4' } }));
    setAuthToken('sesion'); setRevision(3);
    await addExpense(1, 'Material', '2026-12-01', 'Arena', '12', '', undefined, 'synthetic_key_123456');
    const headers = fetchMock.mock.calls[0][1]?.headers as Record<string, string>;
    expect(headers['Idempotency-Key']).toBe('synthetic_key_123456');
    expect(headers['If-Match']).toBe('3');
  });
  it('no reutiliza la revisión global de otra sesión', () => {
    setAuthToken('sesion-anterior');
    setRevision(42);
    setAuthToken('sesion-nueva');
    expect(getCurrentRevision()).toBeNull();
    setRevision(9);
    setAuthToken('sesion-nueva');
    expect(getCurrentRevision()).toBe(9);
  });
  it('no borra una sesión nueva cuando termina el cierre remoto de la anterior', async () => {
    let resolveResponse!: (response: Response) => void;
    vi.spyOn(window, 'fetch').mockImplementation(() => new Promise<Response>((resolve) => { resolveResponse = resolve; }));
    setAuthToken('sesion-anterior');
    const pending = logout();
    setAuthToken('sesion-nueva');
    resolveResponse(new Response(null, { status: 204 }));
    await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED' });
    expect(getAuthToken()).toBe('sesion-nueva');
  });
  it('no cierra una sesión nueva por un 401 tardío de la sesión anterior', async () => {
    let resolveResponse!: (response: Response) => void;
    vi.spyOn(window, 'fetch').mockImplementation(() => new Promise<Response>((resolve) => { resolveResponse = resolve; }));
    const expired = vi.fn();
    window.addEventListener('sefel-session-expired', expired);
    try {
      setAuthToken('sesion-anterior');
      const pending = getResources();
      setAuthToken('sesion-nueva');
      resolveResponse(new Response(JSON.stringify({ detail: 'Expirada' }), { status: 401, headers: { 'Content-Type': 'application/json' } }));
      await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED' });
      expect(getAuthToken()).toBe('sesion-nueva');
      expect(expired).not.toHaveBeenCalled();
    } finally { window.removeEventListener('sefel-session-expired', expired); }
  });
  it('descarta datos de una sesión anterior aunque la respuesta tenga éxito', async () => {
    let resolveResponse!: (response: Response) => void;
    vi.spyOn(window, 'fetch').mockImplementation(() => new Promise<Response>((resolve) => { resolveResponse = resolve; }));
    setAuthToken('sesion-anterior');
    const pending = getResources();
    setAuthToken('sesion-nueva');
    resolveResponse(new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json', 'X-SEFEL-Revision': '999' } }));
    await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED' });
    expect(getAuthToken()).toBe('sesion-nueva');
  });
  it('no sobrescribe la revisión nueva con una respuesta de la sesión anterior', async () => {
    let resolveResponse!: (response: Response) => void;
    vi.spyOn(window, 'fetch').mockImplementation(() => new Promise<Response>((resolve) => { resolveResponse = resolve; }));
    setAuthToken('sesion-anterior');
    const pending = getResources();
    setAuthToken('sesion-nueva');
    setRevision(5);
    resolveResponse(new Response('[]', { status: 200, headers: { 'X-SEFEL-Revision': '999' } }));
    await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED' });
    expect(getCurrentRevision()).toBe(5);
  });
  it('descarta datos si la sesión cambia mientras se lee el cuerpo', async () => {
    let finishBody!: (body: unknown) => void;
    const response = new Response('[]', { status: 200 });
    vi.spyOn(response, 'json').mockImplementation(() => new Promise((resolve) => { finishBody = resolve; }));
    vi.spyOn(window, 'fetch').mockResolvedValue(response);
    setAuthToken('sesion-anterior');
    const pending = getResources();
    await vi.waitFor(() => expect(finishBody).toBeTypeOf('function'));
    setAuthToken('sesion-nueva');
    finishBody([]);
    await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED' });
    expect(getAuthToken()).toBe('sesion-nueva');
  });
  it('no muestra detalles de error de otra sesión si cambia durante la lectura', async () => {
    let finishBody!: (body: unknown) => void;
    const response = new Response('{}', { status: 403 });
    vi.spyOn(response, 'json').mockImplementation(() => new Promise((resolve) => { finishBody = resolve; }));
    vi.spyOn(window, 'fetch').mockResolvedValue(response);
    setAuthToken('sesion-anterior');
    const pending = getResources();
    await vi.waitFor(() => expect(finishBody).toBeTypeOf('function'));
    setAuthToken('sesion-nueva');
    finishBody({ detail: 'detalle privado anterior' });
    await expect(pending).rejects.toMatchObject({ code: 'UNAUTHORIZED', message: 'La sesión cambió mientras se esperaba la respuesta.' });
    expect(getAuthToken()).toBe('sesion-nueva');
  });
  it('cierra la sesión vigente al recibir un 401 de esa sesión', async () => {
    vi.spyOn(window, 'fetch').mockResolvedValue(new Response('{}', { status: 401 }));
    const expired = vi.fn();
    window.addEventListener('sefel-session-expired', expired);
    try {
      setAuthToken('sesion-vigente');
      await expect(getResources()).rejects.toMatchObject({ status: 401 });
      expect(getAuthToken()).toBeNull();
      expect(expired).toHaveBeenCalledOnce();
    } finally { window.removeEventListener('sefel-session-expired', expired); }
  });
  it('rechaza respuestas de estado sin los campos de texto esperados', () => {
    for (const value of [null, [], {}, { service: 'SEFEL', version: 18 }, { service: 1, version: '1.8.0' }, { service: 'x'.repeat(101), version: '1.8.0' }]) {
      expect(() => parseHealthResponse(value)).toThrow('respuesta de estado inválida');
    }
    expect(parseHealthResponse({ service: 'SEFEL', version: '1.8.0-rc5' })).toEqual({ service: 'SEFEL', version: '1.8.0-rc5' });
  });
  it('normalizes an approved HTTPS server and rejects credentials and parameters', () => {
    expect(normalizeApiUrl('https://central.example.cl/')).toBe('https://central.example.cl/v1');
    for (const url of ['https://user:pass@central.example.cl', 'https://central.example.cl/?token=123', 'https://central.example.cl/#fragment']) {
      expect(() => normalizeApiUrl(url)).toThrow();
    }
  });

  it('rejects unknown and obsolete services while accepting the current protocol', () => {
    expect(testCompatibility({ service: 'otro', version: '1.8.0-rc5' }).compatible).toBe(false);
    expect(testCompatibility({ service: 'SEFEL', version: '1.8.0-rc1' }).compatible).toBe(false);
    expect(testCompatibility({ service: 'SEFEL', version: '0.9.0' }).compatible).toBe(false);
    expect(testCompatibility({ service: 'SEFEL', version: '1.8.0-rc5' }).compatible).toBe(true);
  });
});
