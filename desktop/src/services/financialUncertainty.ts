import { APIError } from './api';

export type FinancialKind = 'expense' | 'commitment';

export function uncertainFinancialResult(error: unknown): boolean {
  return !(error instanceof APIError) || ![400, 401, 403, 404, 409, 422].includes(error.status);
}

export function financialMarkerKey(server: string, account: string, projectId: number, kind: FinancialKind): string {
  return `sefel_financial_pending_${encodeURIComponent(server)}_${encodeURIComponent(account.toLowerCase())}_${projectId}_${kind}`;
}

export function clearFinancialAttempt(storage: Storage, key: string): void {
  storage.removeItem(key);
  if (storage.getItem(key) !== null) throw new Error('No se pudo cerrar la revisión de la operación.');
}

export function newFinancialAttempt(storage: Storage, marker: string): string {
  if (storage.getItem(marker) !== null) throw new Error('Existe una operación pendiente de revisión.');
  const key = crypto.randomUUID();
  storage.setItem(marker, key);
  if (storage.getItem(marker) !== key) throw new Error('No se pudo conservar la clave de la operación.');
  return key;
}
