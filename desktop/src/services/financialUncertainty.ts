import { APIError } from './api';

export type FinancialKind = 'expense' | 'commitment';

export function uncertainFinancialResult(error: unknown): boolean {
  return !(error instanceof APIError) || error.status === 0 || error.status === 408 || error.status === 429 || error.status >= 500;
}

export function financialMarkerKey(server: string, account: string, projectId: number, kind: FinancialKind): string {
  return `sefel_financial_pending_${encodeURIComponent(server)}_${encodeURIComponent(account.toLowerCase())}_${projectId}_${kind}`;
}

export function startFinancialAttempt(storage: Storage, key: string): void {
  storage.setItem(key, '1');
  if (storage.getItem(key) !== '1') throw new Error('No se pudo conservar el estado de la operación.');
}

export function clearFinancialAttempt(storage: Storage, key: string): void {
  storage.removeItem(key);
  if (storage.getItem(key) !== null) throw new Error('No se pudo cerrar la revisión de la operación.');
}
