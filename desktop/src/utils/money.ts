import { Decimal } from 'decimal.js';

// Configure Decimal precision for high-precision APU computations (up to 32 digits)
Decimal.set({ precision: 32, rounding: Decimal.ROUND_HALF_UP });

/**
 * Formatea valores monetarios en pesos chilenos a 2 decimales con redondeo contable bancario (HALF_UP).
 * Ejemplo: 1250000.5 -> "$ 1.250.000,50"
 */
export function formatMoney(value: Decimal | string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '$ 0,00';
  try {
    const amount = new Decimal(value);
    if (!amount.isFinite()) return 'Importe inválido';
    const [integer, fraction] = amount.toFixed(2, Decimal.ROUND_HALF_UP).split('.');
    return '$ ' + integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + fraction;
  } catch {
    return 'Importe inválido';
  }
}

/**
 * Formatea cubicaciones a 4 decimales con separador de miles.
 * Ejemplo: 1250.5 -> "1.250,5000"
 */
export function formatCubication(value: Decimal | string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '0,0000';
  try {
    const amount = new Decimal(value);
    if (!amount.isFinite()) return '0,0000';
    const [integer, fraction] = amount.toFixed(4, Decimal.ROUND_HALF_UP).split('.');
    return integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + fraction;
  } catch {
    return '0,0000';
  }
}

/**
 * Formatea factores y rendimientos a 6 decimales.
 * Ejemplo: 0.000125 -> "0,000125"
 */
export function formatFactor(value: Decimal | string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '0,000000';
  try {
    const amount = new Decimal(value);
    if (!amount.isFinite()) return '0,000000';
    const [integer, fraction] = amount.toFixed(6, Decimal.ROUND_HALF_UP).split('.');
    return integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + fraction;
  } catch {
    return '0,000000';
  }
}

/**
 * Formatea consumo de insumos en APU a 6 decimales.
 */
export function formatConsumption(value: Decimal | string | number | null | undefined): string {
  return formatFactor(value);
}

/**
 * Formatea precios de recursos e insumos con hasta 4 decimales (mínimo 2).
 * Ejemplo: 0.0049 -> "$ 0,0049", 1250 -> "$ 1.250,00"
 */
export function formatResourcePrice(value: Decimal | string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '$ 0,00';
  try {
    const amount = new Decimal(value);
    if (!amount.isFinite()) return 'Importe inválido';
    const str = amount.toFixed(4, Decimal.ROUND_HALF_UP);
    const [integer, fraction] = str.split('.');
    let trimmed = fraction;
    while (trimmed.length > 2 && trimmed.endsWith('0')) {
      trimmed = trimmed.slice(0, -1);
    }
    return '$ ' + integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + trimmed;
  } catch {
    return 'Importe inválido';
  }
}

/**
 * Formatea costos unitarios conservando precisión completa (hasta 16 decimales significativos).
 * CR-03 / D-01: Jamás trunca ni redondea prematuramente a $ 0,00 si el valor es positivo.
 * Ejemplo: 0.0049000098000049 -> "$ 0,0049000098000049"
 */
export function formatUnitCost(
  value: Decimal | string | number | null | undefined,
  maxDecimals = 16
): string {
  if (value === null || value === undefined || value === '') return '$ 0,00';
  try {
    const amount = new Decimal(value);
    if (!amount.isFinite()) return 'Importe inválido';
    if (amount.isZero()) return '$ 0,00';

    const fixedStr = amount.toFixed();
    const parts = fixedStr.split('.');
    const integer = parts[0];
    const fraction = parts[1] || '';

    if (fraction.length <= 2) {
      const paddedFraction = fraction.padEnd(2, '0');
      return '$ ' + integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + paddedFraction;
    }

    let trimmedFraction = fraction.slice(0, maxDecimals);
    while (trimmedFraction.length > 2 && trimmedFraction.endsWith('0')) {
      trimmedFraction = trimmedFraction.slice(0, -1);
    }

    return '$ ' + integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + trimmedFraction;
  } catch {
    return 'Importe inválido';
  }
}

/**
 * Multiplica cubicación por costo unitario sin redondeo intermedio prematuro,
 * y redondea el subtotal final a 2 decimales con HALF_UP (D-01).
 */
export function calculateSubtotal(
  unitCost: Decimal | string | number,
  quantity: Decimal | string | number
): Decimal {
  const c = new Decimal(unitCost || 0);
  const q = new Decimal(quantity || 0);
  return c.times(q).toDecimalPlaces(2, Decimal.ROUND_HALF_UP);
}
