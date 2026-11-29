import { describe, it, expect } from 'vitest';
import { Decimal } from 'decimal.js';
import { toWire, APIError } from './api';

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
