/**
 * Utilidades para validación, formateo y cálculo de RUT chileno (Módulo 11)
 */

export function cleanRut(rut: string): string {
  if (!rut) return '';
  return rut.replace(/[^0-9kK]/g, '').toUpperCase();
}

export function calculateDv(body: string | number): string {
  const cleanBody = String(body).replace(/\D/g, '');
  if (!cleanBody) return '';

  let sum = 0;
  let multiplier = 2;

  for (let i = cleanBody.length - 1; i >= 0; i--) {
    sum += parseInt(cleanBody.charAt(i), 10) * multiplier;
    multiplier = multiplier === 7 ? 2 : multiplier + 1;
  }

  const remainder = 11 - (sum % 11);
  if (remainder === 11) return '0';
  if (remainder === 10) return 'K';
  return String(remainder);
}

export function validateRut(rut: string): boolean {
  const cleaned = cleanRut(rut);
  if (!/^(?:[0-9]{1,8}|[0-9]{1,2}(?:\.[0-9]{3}){1,2})-?[0-9kK]$/.test(rut.trim())) return false;

  const body = cleaned.slice(0, -1);
  const dv = cleaned.slice(-1);

  if (!/^\d+$/.test(body) || Number(body) === 0) return false;
  return calculateDv(body) === dv;
}

export function formatRut(rut: string, withDots = true): string {
  const cleaned = cleanRut(rut);
  if (cleaned.length < 2) return cleaned;

  const body = cleaned.slice(0, -1);
  const dv = cleaned.slice(-1);

  if (!withDots) {
    return `${body}-${dv}`;
  }

  // Format with thousand dots
  let formattedBody = '';
  let count = 0;
  for (let i = body.length - 1; i >= 0; i--) {
    formattedBody = body.charAt(i) + formattedBody;
    count++;
    if (count === 3 && i > 0) {
      formattedBody = '.' + formattedBody;
      count = 0;
    }
  }

  return `${formattedBody}-${dv}`;
}

export function looksLikeRut(val: string): boolean {
  const cleaned = cleanRut(val);
  return cleaned.length >= 7 && /^\d+[0-9K]$/.test(cleaned);
}
