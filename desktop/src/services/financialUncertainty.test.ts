import { expect, it } from 'vitest';
import { APIError } from './api';
import { clearFinancialAttempt, financialMarkerKey, newFinancialAttempt, uncertainFinancialResult } from './financialUncertainty';

it('conserva solo un marcador por cuenta, proyecto y tipo hasta la revisión', () => {
  const data = new Map<string, string>();
  const storage = { getItem: (key: string) => data.get(key) ?? null, setItem: (key: string, value: string) => { data.set(key, value); }, removeItem: (key: string) => { data.delete(key); } } as Storage;
  const key = financialMarkerKey('https://central.example/v1', 'Andrea', 4, 'expense');
  const attempt = newFinancialAttempt(storage, key);
  expect(storage.getItem(key)).toBe(attempt);
  expect(storage.getItem(financialMarkerKey('https://central.example/v1', 'Andrea', 5, 'expense'))).toBeNull();
  expect(storage.getItem(financialMarkerKey('https://central.example/v1', 'Andrea', 4, 'commitment'))).toBeNull();
  expect(storage.getItem(financialMarkerKey('https://central.example/v1', 'Otra', 4, 'expense'))).toBeNull();
  expect(storage.getItem(financialMarkerKey('https://otra.example/v1', 'Andrea', 4, 'expense'))).toBeNull();
  clearFinancialAttempt(storage, key);
  expect(storage.getItem(key)).toBeNull();
});

it('trata fallos de transporte, servidor y respuesta desconocida como inciertos', () => {
  for (const error of [new APIError(0, 'red'), new APIError(302, 'redirección'), new APIError(408, 'tiempo'), new APIError(425, 'pendiente'), new APIError(429, 'límite'), new APIError(499, 'interrumpido'), new APIError(500, 'servidor'), new Error('fallo')]) expect(uncertainFinancialResult(error)).toBe(true);
  for (const status of [400, 401, 403, 404, 409, 422]) expect(uncertainFinancialResult(new APIError(status, 'rechazo'))).toBe(false);
});

it('genera una clave única persistida sin reemplazar una operación pendiente', () => {
  const data = new Map<string, string>();
  const storage = { getItem: (key: string) => data.get(key) ?? null, setItem: (key: string, value: string) => { data.set(key, value); }, removeItem: (key: string) => { data.delete(key); } } as Storage;
  const first = newFinancialAttempt(storage, 'marcador');
  expect(first).toMatch(/^[A-Za-z0-9_-]{16,128}$/);
  expect(storage.getItem('marcador')).toBe(first);
  expect(() => newFinancialAttempt(storage, 'marcador')).toThrow();
  clearFinancialAttempt(storage, 'marcador');
  expect(newFinancialAttempt(storage, 'marcador')).not.toBe(first);
});
