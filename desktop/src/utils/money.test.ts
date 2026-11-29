import { describe, expect, it } from 'vitest';
import { Decimal } from 'decimal.js';
import {
  formatMoney,
  formatCubication,
  formatFactor,
  formatConsumption,
  formatResourcePrice,
  formatUnitCost,
  calculateSubtotal,
} from './money';

describe('moneda chilena', () => {
  it('conserva centavos y redondea mitades hacia arriba', () => {
    expect(formatMoney('0.49')).toBe('$ 0,49');
    expect(formatMoney('49')).toBe('$ 49,00');
    expect(formatMoney('0.005')).toBe('$ 0,01');
    expect(formatMoney('-0.005')).toBe('$ -0,01');
  });
  it('preserva importes superiores a la precisión de Number', () => {
    expect(formatMoney('9007199254740993.49')).toBe('$ 9.007.199.254.740.993,49');
    expect(formatMoney('invalid')).toBe('Importe inválido');
    expect(formatMoney('Infinity')).toBe('Importe inválido');
  });
});

describe('precisión extendida: cubicaciones (4 decimales)', () => {
  it('formatea cubicaciones a 4 decimales con separador de miles y coma decimal', () => {
    expect(formatCubication('1234.5678')).toBe('1.234,5678');
    expect(formatCubication('1')).toBe('1,0000');
    expect(formatCubication('0.0001')).toBe('0,0001');
    expect(formatCubication(null)).toBe('0,0000');
    expect(formatCubication('invalid')).toBe('0,0000');
  });
});

describe('precisión extendida: factores y rendimientos (6 decimales)', () => {
  it('formatea rendimientos a 6 decimales', () => {
    expect(formatFactor('0.000125')).toBe('0,000125');
    expect(formatFactor('1.5')).toBe('1,500000');
    expect(formatFactor(null)).toBe('0,000000');
    expect(formatFactor('invalid')).toBe('0,000000');
  });
  it('formatConsumption formatea igual que formatFactor', () => {
    expect(formatConsumption('0.000125')).toBe('0,000125');
  });
});

describe('precisión de precios de insumos (hasta 4 decimales)', () => {
  it('muestra hasta 4 decimales si existen o al menos 2', () => {
    expect(formatResourcePrice('0.0049')).toBe('$ 0,0049');
    expect(formatResourcePrice('1250.5')).toBe('$ 1.250,50');
    expect(formatResourcePrice('1250')).toBe('$ 1.250,00');
    expect(formatResourcePrice('0.00491')).toBe('$ 0,0049');
  });
});

describe('D-01: Costos Unitarios de Alta Precisión (hasta 16 decimales)', () => {
  it('no redondea prematuramente a $ 0,00 valores pequeños positivos', () => {
    expect(formatUnitCost('0.0049000098000049')).toBe('$ 0,0049000098000049');
    expect(formatUnitCost('0.0000001')).toBe('$ 0,0000001');
    expect(formatUnitCost('0')).toBe('$ 0,00');
  });

  it('cumple el caso de aceptación obligatorio D-01', () => {
    // Precio 0,0049, Consumo 1,000001, Factor 1,000001, Cantidad 100
    const price = new Decimal('0.0049');
    const consumption = new Decimal('1.000001');
    const factor = new Decimal('1.000001');
    const quantity = new Decimal('100');

    // Costo unitario exacto: 0.0049 * 1.000001 * 1.000001 = 0.0049000098000049
    const unitCost = price.times(consumption).times(factor);
    expect(unitCost.toString()).toBe('0.0049000098000049');
    expect(formatUnitCost(unitCost)).toBe('$ 0,0049000098000049');

    // Subtotal: 100 * 0.0049000098000049 = 0.49000098000049 -> $ 0,49
    const subtotal = calculateSubtotal(unitCost, quantity);
    expect(subtotal.toString()).toBe('0.49');
    expect(formatMoney(subtotal)).toBe('$ 0,49');
  });
});
