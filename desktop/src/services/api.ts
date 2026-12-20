import { Decimal } from 'decimal.js';
import { isTauri } from '@tauri-apps/api/core';
import { fetch as tauriFetch } from '@tauri-apps/plugin-http';
import type {
  Resource,
  Contact,
  Item,
  APU,
  APUComponent,
  BudgetSummary,
  Budget,
  BudgetLine,
  Project,
  CostSummaryRow,
  Expense,
  Commitment,
  Company,
  Account,
  SecurityEvent,
  CustomerDocument,
  WireValue,
  CallRequest,
  IpBlock,
  UserRole,
} from '../types/api';

export const DEFAULT_SERVER_URL = 'https://sefel.example.invalid/v1';

export function normalizeApiUrl(rawUrl: string): string {
  let clean = rawUrl.trim().replace(/\/+$/, '');
  if (!clean.startsWith('http://') && !clean.startsWith('https://')) {
    clean = 'https://' + clean;
  }
  if (!clean.endsWith('/v1')) {
    clean += '/v1';
  }
  const parsed = new URL(clean);
  const local = ['localhost', '127.0.0.1'].includes(parsed.hostname);
  if (
    parsed.username ||
    parsed.password ||
    parsed.search ||
    parsed.hash ||
    (parsed.protocol !== 'https:' &&
      !(
        (import.meta.env.DEV ||
          import.meta.env.MODE === 'staging' ||
          import.meta.env.VITE_BUILD_PROFILE === 'staging') &&
        local &&
        parsed.protocol === 'http:'
      ))
  ) {
    throw new Error('Se requiere una dirección HTTPS válida sin credenciales ni parámetros.');
  }
  return clean;
}

export function getApiBaseUrl(): string {
  const custom =
    import.meta.env.DEV && typeof window !== 'undefined'
      ? localStorage.getItem('sefel_api_base_url')
      : null;
  if (custom && custom.trim()) return normalizeApiUrl(custom.trim());
  return typeof import.meta.env.VITE_API_BASE_URL === 'string' &&
    import.meta.env.VITE_API_BASE_URL.trim()
    ? normalizeApiUrl(import.meta.env.VITE_API_BASE_URL)
    : DEFAULT_SERVER_URL;
}

export function setApiBaseUrl(url: string | null) {
  if (!import.meta.env.DEV) {
    if (url && normalizeApiUrl(url) !== getApiBaseUrl())
      throw new Error('La dirección de producción se configura durante el despliegue.');
    return;
  }
  if (typeof window !== 'undefined') {
    if (url && url.trim()) {
      localStorage.setItem('sefel_api_base_url', normalizeApiUrl(url.trim()));
    } else {
      localStorage.removeItem('sefel_api_base_url');
    }
  }
}

export class APIError extends Error {
  status: number;
  method?: string;
  code?:
    | 'CONNECTION'
    | 'CERTIFICATE'
    | 'UNAUTHORIZED'
    | 'FORBIDDEN'
    | 'INCOMPATIBLE'
    | 'RATE_LIMITED'
    | 'SERVER_ERROR'
    | 'CONFLICT'
    | 'UNKNOWN';

  constructor(status: number, message: string, method?: string, code?: APIError['code']) {
    super(message);
    this.name = 'APIError';
    this.status = status;
    this.method = method;
    this.code = code;
  }
}

export function toWire(value: unknown): WireValue {
  if (value instanceof Decimal) return { $decimal: value.toString() };
  if (value instanceof Uint8Array) return { $bytes: btoa(String.fromCharCode(...value)) };
  if (Array.isArray(value)) return value.map(toWire);
  if (value && typeof value === 'object') {
    const out: Record<string, WireValue> = {};
    for (const [k, v] of Object.entries(value)) out[k] = toWire(v);
    return out;
  }
  return value as WireValue;
}

function isWireDecimal(val: unknown): val is { $decimal: string } {
  return (
    typeof val === 'object' &&
    val !== null &&
    '$decimal' in val &&
    typeof (val as { $decimal: unknown }).$decimal === 'string'
  );
}

function isWireBytes(val: unknown): val is { $bytes: string } {
  return (
    typeof val === 'object' &&
    val !== null &&
    '$bytes' in val &&
    typeof (val as { $bytes: unknown }).$bytes === 'string'
  );
}

function fromWire(value: WireValue): unknown {
  if (isWireDecimal(value)) return new Decimal(value.$decimal);
  if (isWireBytes(value)) {
    const binary = atob(value.$bytes);
    return new Uint8Array(binary.split('').map((c) => c.charCodeAt(0)));
  }
  if (Array.isArray(value)) return value.map(fromWire);
  if (value && typeof value === 'object') {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) out[k] = fromWire(v);
    return out;
  }
  return value;
}

let authToken: string | null = null;
let currentRevision: number | null = null;

export function setAuthToken(token: string | null) {
  if (token !== authToken) currentRevision = null;
  authToken = token;
  if (!token) currentRevision = null;
  if (typeof window !== 'undefined') {
    localStorage.removeItem('sefel_token');
    localStorage.removeItem('sefel_user');
  }
}

export function getAuthToken(): string | null {
  return authToken;
}

export function setRevision(rev: number) {
  currentRevision = rev;
}

export function getCurrentRevision(): number | null {
  return currentRevision;
}

export function isTauriEnvironment(): boolean {
  try {
    return isTauri();
  } catch {
    return (
      typeof window !== 'undefined' &&
      Boolean((window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__)
    );
  }
}

export async function httpFetch(
  input: string | URL | Request,
  init?: RequestInit
): Promise<Response> {
  if (isTauriEnvironment()) {
    return await tauriFetch(input, init);
  }
  return await window.fetch(input, init);
}

interface RequestOptions extends RequestInit {
  ifMatch?: string | number | null;
  binaryResponse?: boolean;
}

export interface ApiResponse<T> {
  data: T;
  revision: number;
  budgetRevision?: string | null;
  headers: Headers;
}

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<ApiResponse<T>> {
  const requestToken = authToken;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'User-Agent': 'SEFEL Desktop/2.0.0',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (requestToken) headers['Authorization'] = `Bearer ${requestToken}`;

  // H09 Concurrencia:
  // Si se proporciona una revisión específica (p.ej. X-SEFEL-Budget-Revision), se envía tal cual en If-Match.
  // Si no se proporcionó ifMatch pero headers['If-Match'] ya está definido, se respeta sin sobreescribir.
  // En caso contrario, para mutaciones se envía la revisión global actual si existe.
  if (options.ifMatch !== undefined && options.ifMatch !== null) {
    headers['If-Match'] = String(options.ifMatch);
  } else if (
    !headers['If-Match'] &&
    currentRevision !== null &&
    options.method !== 'GET' &&
    options.method !== 'HEAD'
  ) {
    headers['If-Match'] = String(currentRevision);
  }

  const baseUrl = getApiBaseUrl();
  let response: Response;
  try {
    response = await httpFetch(`${baseUrl}${endpoint}`, { ...options, headers });
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    const lower = msg.toLowerCase();
    if (
      lower.includes('cert') ||
      lower.includes('ssl') ||
      lower.includes('tls') ||
      lower.includes('authority')
    ) {
      throw new APIError(
        0,
        `Error de seguridad TLS/SSL al conectar con ${baseUrl}. Verifique el certificado del servidor.`,
        options.method,
        'CERTIFICATE'
      );
    }
    throw new APIError(
      0,
      `No se pudo conectar con el servidor en ${baseUrl}. Verifique su red y la dirección configurada. (${msg})`,
      options.method,
      'CONNECTION'
    );
  }

  if (requestToken && requestToken !== authToken) {
    throw new APIError(0, 'La sesión cambió mientras se esperaba la respuesta.', options.method, 'UNAUTHORIZED');
  }

  const newRevision = response.headers.get('X-SEFEL-Revision');
  if (newRevision !== null && requestToken === authToken) currentRevision = parseInt(newRevision, 10);
  const budgetRevision = response.headers.get('X-SEFEL-Budget-Revision');

  if (!response.ok) {
    let detail = '';
    try {
      const errorData = (await response.json()) as { detail?: string };
      if (errorData.detail) detail = errorData.detail;
    } catch {
      // ignore json parse error
    }

    if (requestToken && requestToken !== authToken) {
      throw new APIError(0, 'La sesión cambió mientras se esperaba la respuesta.', options.method, 'UNAUTHORIZED');
    }

    if (response.status === 401) {
      if (requestToken && requestToken === authToken) {
        setAuthToken(null);
        window.dispatchEvent(new Event('sefel-session-expired'));
      }
      throw new APIError(
        401,
        detail || 'No se pudo iniciar sesión. Revise sus datos y el segundo factor si corresponde.',
        options.method,
        'UNAUTHORIZED'
      );
    }
    if (response.status === 403) {
      throw new APIError(
        403,
        detail || 'Acceso denegado: IP o cuenta bloqueada por seguridad.',
        options.method,
        'FORBIDDEN'
      );
    }
    if (response.status === 409) {
      throw new APIError(
        409,
        detail || 'El presupuesto cambió en otra sesión. Recargue los datos antes de guardar.',
        options.method,
        'CONFLICT'
      );
    }
    if (response.status === 429) {
      throw new APIError(
        429,
        detail || 'Demasiados intentos fallidos. Espere un momento antes de volver a intentar.',
        options.method,
        'RATE_LIMITED'
      );
    }
    if (response.status >= 500) {
      throw new APIError(
        response.status,
        detail ||
          `El servidor central experimentó un error interno (${response.status}). Contacte al administrador.`,
        options.method,
        'SERVER_ERROR'
      );
    }
    throw new APIError(
      response.status,
      detail || `Error ${response.status} en la operación.`,
      options.method,
      'UNKNOWN'
    );
  }

  if (response.status === 204)
    return {
      data: null as unknown as T,
      revision: currentRevision ?? 0,
      budgetRevision,
      headers: response.headers,
    };
  if (options.binaryResponse) {
    const binary = await response.arrayBuffer();
    if (requestToken && requestToken !== authToken) throw new APIError(0, 'La sesión cambió mientras se esperaba la respuesta.', options.method, 'UNAUTHORIZED');
    return { data: binary as T, revision: currentRevision ?? 0, budgetRevision, headers: response.headers };
  }
  const raw = (await response.json()) as WireValue;
  if (requestToken && requestToken !== authToken) {
    throw new APIError(0, 'La sesión cambió mientras se esperaba la respuesta.', options.method, 'UNAUTHORIZED');
  }
  const data = fromWire(raw) as T;
  return { data, revision: currentRevision ?? 0, budgetRevision, headers: response.headers };
}

export async function login(credentials: {
  name: string;
  password: string;
  second_factor?: string;
}) {
  const { data } = await request<{ token: string; account: string; expires_in: number }>('/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  });
  setAuthToken(data.token);
  return data;
}

export async function logout() {
  const closingToken = authToken;
  try {
    await request('/logout', { method: 'POST' });
  } finally {
    if (authToken === closingToken) setAuthToken(null);
  }
}

export interface HealthInfo {
  service: string;
  version: string;
  compatible: boolean;
  message?: string;
}

export function parseHealthResponse(value: unknown): { service: string; version: string } {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new APIError(0, 'El servidor devolvió una respuesta de estado inválida.', 'GET', 'INCOMPATIBLE');
  }
  const payload = value as Record<string, unknown>;
  if (typeof payload.service !== 'string' || typeof payload.version !== 'string' ||
      payload.service.length > 100 || payload.version.length > 100) {
    throw new APIError(0, 'El servidor devolvió una respuesta de estado inválida.', 'GET', 'INCOMPATIBLE');
  }
  return { service: payload.service, version: payload.version };
}

export function testCompatibility(health: { service: string; version: string }): {
  compatible: boolean;
  message?: string;
} {
  if (health.service !== 'SEFEL') {
    return { compatible: false, message: `Servicio no reconocido: ${health.service}` };
  }
  const match = health.version.match(/^(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?$/);
  if (!match) {
    return {
      compatible: false,
      message: `Formato de versión de servidor no válido: ${health.version}`,
    };
  }
  const major = parseInt(match[1], 10);
  const minor = parseInt(match[2], 10);
  const patch = parseInt(match[3], 10);
  const rc = match[4] ? parseInt(match[4], 10) : null;

  if (major < 1) {
    return {
      compatible: false,
      message: `Servidor incompatible (${health.version}). Se requiere SEFEL 1.8.0-rc2 o superior.`,
    };
  }
  if (major === 1) {
    if (minor < 8) {
      return {
        compatible: false,
        message: `Servidor incompatible (${health.version}). Se requiere SEFEL 1.8.0-rc2 o superior.`,
      };
    }
    if (minor === 8 && patch === 0 && rc !== null && rc < 2) {
      return {
        compatible: false,
        message: `Servidor incompatible (${health.version}). Se requiere al menos versión 1.8.0-rc2.`,
      };
    }
  }
  return { compatible: true };
}

export async function healthCheck(): Promise<HealthInfo> {
  const baseUrl = getApiBaseUrl();
  const rootUrl = baseUrl.replace(/\/v1\/?$/, '');
  let raw: unknown = null;

  try {
    const res = await httpFetch(`${rootUrl}/health`, { method: 'GET' });
    if (res.ok) raw = await res.json();
  } catch {
    // fallback
  }

  if (!raw) {
    try {
      const res = await httpFetch(`${baseUrl}/health`, { method: 'GET' });
      if (res.ok) raw = await res.json();
    } catch {
      // fallback
    }
  }

  if (!raw) {
    const { data } = await request<unknown>('/health', {
      method: 'GET',
    });
    raw = data;
  }

  const health = parseHealthResponse(raw);
  const compat = testCompatibility(health);
  return {
    service: health.service,
    version: health.version,
    compatible: compat.compatible,
    message: compat.message,
  };
}

// ============================================
// RPC Call Helper
// ============================================

export interface CallOptions {
  ifMatch?: string | number | null;
  idempotencyKey?: string;
}

async function call<T>(
  method: string,
  args: unknown[] = [],
  kwargs: Record<string, unknown> = {},
  options?: CallOptions,
  userActivity = false
): Promise<ApiResponse<T>> {
  const wirePayload = toWire({ method, args, kwargs }) as unknown as CallRequest;
  return request<T>('/call', {
    method: 'POST',
    body: JSON.stringify(wirePayload),
    ifMatch: options?.ifMatch,
    headers: { ...(userActivity ? { 'X-SEFEL-User-Activity': '1' } : {}), ...(options?.idempotencyKey ? { 'Idempotency-Key': options.idempotencyKey } : {}) },
  });
}

function mutate<T>(
  method: string,
  args: unknown[],
  kwargs: Record<string, unknown> = {},
  options?: CallOptions
) {
  return call<T>(method, args, kwargs, options, true);
}


// ============================================
// READ Methods
// ============================================

export interface PriceReference {
  id: number; resource_id: number; source: string; product_id: string; sku_id: string;
  url: string; package_quantity: string; package_unit: string; target_unit: string;
  price_clp: number; normalized_unit_price: string; observed_at: string;
}

export interface SodimacReference extends PriceReference { resource_code: string; resource_name: string }
export interface SodimacSearchResult { mode: string; live_status: string; references: SodimacReference[] }
export interface SodimacCatalog { observed_at: string | null; categories: string[]; coverage: string; status?: 'idle' | 'updating' | 'complete' | 'failed'; products: { name: string; url: string; prices_clp: string[]; product_id?: string; sku_id?: string }[] }
export async function getSodimacCatalog() { return (await request<SodimacCatalog>('/sodimac/catalog', { method: 'GET' })).data; }
export async function refreshSodimacCatalog() { return (await request<{ status: 'updating' }>('/sodimac/catalog', { method: 'POST' })).data; }
export interface SodimacIndexedCatalog { total: number; status: 'idle' | 'updating' | 'complete' | 'failed' | 'stopped'; progress: { category: string; next_page: number; total_pages: number; limited: boolean }[]; products: { name: string; url: string; prices_clp: string[]; sku_id?: string; product_id?: string; observed_at: string }[] }
export async function getSodimacIndexedCatalog(query: string, offset: number) { return (await request<SodimacIndexedCatalog>(`/sodimac/catalog-v2?q=${encodeURIComponent(query)}&offset=${offset}`, { method: 'GET' })).data; }
export async function refreshSodimacIndexedCatalog() { return (await request<{ status: 'updating' }>('/sodimac/catalog-v2', { method: 'POST' })).data; }
export async function stopSodimacIndexedCatalog() { return (await request<{ status: string }>('/sodimac/catalog-v2', { method: 'DELETE' })).data; }
export async function searchSodimacReferences(query: string) {
  return (await call<SodimacSearchResult>('search_sodimac_references', [query, 30])).data;
}

/** Referencias externas observadas; no representan el precio aprobado del catálogo. */
export async function getPriceReferences(resourceId: number) {
  return (await call<PriceReference[]>('price_references', [resourceId])).data;
}
export interface PriceReferenceImpact {
  resource_id: number; resource_code: string;
  current_master_price: Decimal | string; candidate_unit_price: Decimal | string; delta: Decimal | string;
  affected_apus: { id: number; code: string; name: string; consumption: Decimal | string }[];
  affected_draft_budgets: { id: number; code: string; project: string }[];
  issued_budgets_modified: number;
}
/** Lectura de impacto sin modificar precios ni documentos. */
export async function getPriceReferenceImpact(resourceId: number, candidate: string) {
  return (await call<PriceReferenceImpact>('evaluate_price_impact', [resourceId, candidate])).data;
}
export async function recordPriceReference(args: [number, string, string, string, string, string, string, number], revision: number) {
  return (await mutate<{ id: number }>('record_price_reference', args, {}, { ifMatch: revision })).data;
}

export interface ExpiringQuote {
  id: number; code: string; project: string; client: string; days: number;
  valid_from: string; valid_until: string; days_remaining: number; status: string;
  project_state: string | null;
}
export type QuoteValidity = { status: 'sin_vigencia_registrada' } | {
  status: 'programada' | 'vigente' | 'vence_pronto' | 'vencida';
  days: number; valid_from: string; valid_until: string; days_remaining: number;
};
export async function getQuoteValidity(budgetId: number, asOf: string, warningDays: number) {
  return (await call<QuoteValidity>('quote_validity', [budgetId, asOf, warningDays])).data;
}

/** Consulta informativa; no cambia estados de cotizaciones ni obras. */
export async function getExpiringQuotes(asOf: string, warningDays: number) {
  return (await call<ExpiringQuote[]>('expiring_quotes', [asOf, warningDays])).data;
}

export async function getAllowed(permission = 'business') {
  const { data } = await call<boolean>('allowed', [permission]);
  return data;
}

export async function getRole() {
  const { data } = await call<UserRole>('role');
  return data;
}

export async function getResources(search?: string, category?: string) {
  const args = search !== undefined || category !== undefined ? [search ?? '', category ?? ''] : [];
  const { data } = await call<Resource[]>('resources', args);
  return data;
}

export async function getContacts(kind: 'Cliente' | 'Proveedor', search?: string) {
  const { data } = await call<Contact[]>('contacts', [kind, search ?? '']);
  return data;
}

export async function getItems() {
  const { data } = await call<Item[]>('items', []);
  return data;
}

export async function getAPUs() {
  const { data } = await call<APU[]>('apus', []);
  return data;
}

export async function getAPUBreakdown(aid: number) {
  const { data } = await call<APUComponent[]>('apu_breakdown', [aid]);
  return data;
}

export async function getAPUTemplateCost(aid: number) {
  const { data } = await call<Decimal>('apu_template_cost', [aid]);
  return data;
}

export async function getAPUCost(iid: number) {
  const { data } = await call<Decimal>('apu_cost', [iid]);
  return data;
}

export async function getBreakdown(iid: number) {
  const { data } = await call<APUComponent[]>('breakdown', [iid]);
  return data;
}

export async function getItemAPUs(iid: number) {
  const { data } = await call<{ aid: number; factor: string }[]>('item_apus', [iid]);
  return data;
}

export async function getAPUItems(aid: number) {
  const { data } = await call<Item[]>('apu_items', [aid]);
  return data;
}

export async function getBudgetSummaries() {
  const { data } = await call<BudgetSummary[]>('budget_summaries', []);
  return data;
}

export interface BudgetDetailResult {
  budget: Budget;
  revision: string | null;
}

export interface BudgetLinesResult {
  budgetId: number;
  lines: BudgetLine[];
  revision: string | null;
}

export async function getBudget(bid: number): Promise<BudgetDetailResult> {
  const { data, budgetRevision } = await call<Budget>('budget', [bid]);
  return {
    budget: data,
    revision: budgetRevision ? String(budgetRevision) : null,
  };
}

export async function getDraftDeletionPreview(bid: number) {
  const result = await call<Budget>('budget', [bid]);
  const revision = result.headers.get('X-SEFEL-Revision');
  if (!revision || !/^\d+$/.test(revision)) throw new Error('No se recibió la revisión del servidor.');
  return { budget: result.data, revision };
}

export async function deleteDraftBudget(bid: number, revision: string) {
  return (await mutate<{ deleted: boolean }>('delete_draft_budget', [bid], {}, { ifMatch: revision })).data;
}

export async function getLines(bid: number): Promise<BudgetLinesResult> {
  const { data, budgetRevision } = await call<BudgetLine[]>('lines', [bid]);
  return {
    budgetId: bid,
    lines: data || [],
    revision: budgetRevision ? String(budgetRevision) : null,
  };
}

export async function getTotal(bid: number) {
  const { data } = await call<Decimal>('total', [bid]);
  return data;
}

export async function getTotalSnapshot(bid: number) {
  const { data, budgetRevision } = await call<Decimal>('total', [bid]);
  return { total: data, revision: budgetRevision ? String(budgetRevision) : null };
}

export interface BudgetTaxComponent {
  id: number;
  name: string;
  category: string;
  tax_treatment: 'creditable_included' | 'full_cost' | null;
  cost_category?: string | null;
}

export async function getBudgetTaxComponents(bid: number) {
  const { data, budgetRevision } = await call<BudgetTaxComponent[]>('budget_tax_components', [bid]);
  return { components: data, revision: budgetRevision ? String(budgetRevision) : null };
}

export async function setBudgetComponentTax(bid: number, resourceId: number, treatment: 'creditable_included' | 'full_cost', revision: string) {
  return (await mutate<unknown>('set_budget_component_tax', [bid, resourceId, treatment], {}, { ifMatch: revision })).data;
}

export async function setBudgetComponentCategory(bid: number, resourceId: number, category: 'Mano de obra' | 'Ingeniería', revision: string) {
  return (await mutate<unknown>('set_budget_component_category', [bid, resourceId, category], {}, { ifMatch: revision })).data;
}

export interface BudgetSalePricing {
  direct_cost: string;
  overhead: string;
  profit: string;
  net: string;
  vat: string;
  gross_total: string;
  vat_rate: string;
  gross_override: string | null;
  costs_by_category?: Record<string, string>;
  recoverable_purchase_vat?: string;
}

export async function getBudgetSalePricing(bid: number) {
  const { data, budgetRevision } = await call<BudgetSalePricing | null>('budget_sale_pricing', [bid]);
  return { pricing: data, revision: budgetRevision ? String(budgetRevision) : null };
}

export async function setBudgetSalePricing(bid: number, grossTotal: string | null, overhead: string, revision: string) {
  return (await mutate<unknown>('set_budget_sale_pricing', [bid, grossTotal, overhead], {}, { ifMatch: revision })).data;
}

export async function getProjects() {
  const { data } = await call<Project[]>('projects', []);
  return data;
}

export async function getCostSummary(pid: number) {
  const { data } = await call<CostSummaryRow[]>('cost_summary', [pid]);
  return data;
}

export async function getExpenses(pid: number) {
  const { data } = await call<Expense[]>('expenses', [pid]);
  return data;
}

export async function getCommitments(pid: number) {
  const { data } = await call<Commitment[]>('commitments', [pid]);
  return data;
}

export interface ActiveProjectFinancials {
  active_projects: number;
  has_recorded_expenses: boolean;
  planned: Decimal;
  actual: Decimal;
  committed: Decimal;
  balance: Decimal;
  available: Decimal;
}

export async function getActiveProjectFinancials(): Promise<ActiveProjectFinancials> {
  const { data } = await call<ActiveProjectFinancials>('active_project_financials', []);
  return data;
}

export async function getCompany() {
  const { data } = await call<Company>('company', []);
  return data;
}

export async function getAccounts() {
  const { data } = await call<Account[]>('accounts', []);
  return data;
}

export async function getSecurityEvents() {
  const { data } = await call<SecurityEvent[]>('security_events', []);
  return data;
}

export async function getRevision() {
  const { data } = await call<number>('revision', []);
  return data;
}

export interface ProjectBudgetLink { id: number; code: string; project: string; status: string }
export async function getClientCapabilities(): Promise<string[]> {
  const { data } = await call<unknown>('client_capabilities');
  if (!Array.isArray(data) || !data.every((value) => typeof value === 'string')) {
    throw new APIError(0, 'El servidor no confirmó sus capacidades.', 'GET', 'INCOMPATIBLE');
  }
  return data;
}
export interface ProjectBudgetItems {
  id: number; code: string; project: string; status: string;
  lines: { line_id: number; code: string; name: string; unit: string; quantity: Decimal }[];
}
export async function getProjectBudgetItems(projectId: number, budgetId: number) {
  return (await call<ProjectBudgetItems>('project_budget_items', [projectId, budgetId])).data;
}
export async function createProject(name: string, clientId: number | null, revision: number) {
  return (await mutate<number>('create_project', [name, clientId], {}, { ifMatch: revision })).data;
}
export async function assignProjectBudget(pid: number, bid: number, revision: number) {
  return (await mutate<{ assigned: boolean }>('assign_project_budget', [pid, bid], {}, { ifMatch: revision })).data;
}
export async function getBudgetProject(bid: number) {
  return (await call<{ id: number; project_code: string } | null>('budget_project', [bid])).data;
}
export async function getProjectBudgetLinks(pid: number) {
  return (await call<ProjectBudgetLink[]>('project_budget_links', [pid])).data;
}
export async function linkProjectBudget(pid: number, bid: number, revision: number) {
  return (await mutate<unknown>('link_project_budget', [pid, bid], {}, { ifMatch: revision })).data;
}

export async function getDocumentBytes(bid: number): Promise<Uint8Array> {
  const { data } = await call<Uint8Array>('document_bytes', [bid]);
  return data;
}

export async function getCustomerDocument(bid: number) {
  const { data } = await call<CustomerDocument>('customer_document', [bid]);
  return data;
}

// ============================================
// WRITE Methods
// ============================================

export async function removeCatalogRecord(catalog: 'resources' | 'items' | 'apu_catalog', id: number) {
  const { data } = await mutate<{ deleted: boolean; deactivated: boolean }>('remove_catalog_record', [catalog, id]);
  return data;
}

export async function saveResource(
  code: string,
  name: string,
  category: string,
  unit: string,
  price: string | Decimal,
  active = true,
  rid?: number,
  supplierId?: number
) {
  const args: unknown[] = [code, name, category, unit, price.toString(), active];
  if (rid !== undefined || supplierId !== undefined) {
    args.push(rid ?? null);
    if (supplierId !== undefined) args.push(supplierId);
  }
  const { data } = await mutate<number>('save_resource', args);
  return data;
}

export async function saveItem(
  code: string,
  name: string,
  description: string,
  unit: string,
  active = true,
  iid?: number,
  createApu = true
) {
  const args: unknown[] = [code, name, description, unit, active];
  if (iid !== undefined || createApu !== undefined) {
    args.push(iid ?? null);
    if (createApu !== undefined) args.push(createApu);
  }
  const { data } = await mutate<number>('save_item', args);
  return data;
}

export async function setAPUComponent(aid: number, rid: number, consumption: string | Decimal) {
  const { data } = await mutate<void>('set_apu_component', [aid, rid, consumption.toString()]);
  return data;
}

export async function removeAPUComponent(aid: number, rid: number) {
  const { data } = await mutate<void>('remove_apu_component', [aid, rid]);
  return data;
}

export async function saveAPU(
  code: string,
  name: string,
  unit: string,
  active = true,
  aid?: number
) {
  const args: unknown[] = [code, name, unit, active];
  if (aid !== undefined) args.push(aid);
  const { data } = await mutate<number>('save_apu', args);
  return data;
}

export async function linkAPU(iid: number, aid: number, factor = '1') {
  const { data } = await mutate<void>('link_apu', [iid, aid, factor]);
  return data;
}

export async function unlinkAPU(iid: number, aid: number) {
  const { data } = await mutate<void>('unlink_apu', [iid, aid]);
  return data;
}

export async function duplicateBudget(sourceId: number, date: string, revision: number) {
  if (!Number.isSafeInteger(sourceId) || sourceId <= 0 || !Number.isSafeInteger(revision) || revision < 0) {
    throw new Error('Se requiere un presupuesto y una revisión global válidos.');
  }
  const { data } = await mutate<number>('duplicate_budget', [sourceId, date], {}, { ifMatch: revision });
  if (!Number.isSafeInteger(data) || data <= 0) {
    throw new Error('No se pudo identificar el borrador creado. Revise la lista antes de reintentar.');
  }
  return data;
}

export async function saveBudget(
  code: string,
  date: string,
  project: string,
  client = '',
  bid?: number,
  clientId?: number,
  options?: { ifMatch?: string | number | null }
) {
  const args: unknown[] = [code, date, project, client];
  if (bid !== undefined || clientId !== undefined) {
    args.push(bid ?? null);
    if (clientId !== undefined) args.push(clientId);
  }
  const { data } = await mutate<number>('save_budget', args, {}, options);
  return data;
}

export async function addLine(
  bid: number,
  iid: number,
  quantity: string | Decimal,
  options?: { ifMatch?: string | number | null }
) {
  const { data } = await mutate<number>('add_line', [bid, iid, quantity.toString()], {}, options);
  return data;
}

export async function removeLine(
  bid: number,
  lid: number,
  options?: { ifMatch?: string | number | null }
) {
  const { data } = await mutate<void>('remove_line', [bid, lid], {}, options);
  return data;
}

export async function issueBudgetWithValidity(bid: number, validFrom: string, days: number, revision: string) {
  return (await mutate<void>('issue_classified_with_validity', [bid, validFrom, days], {}, { ifMatch: revision })).data;
}

export async function issueBudget(bid: number, options?: { ifMatch?: string | number | null }) {
  const { data } = await mutate<number>('issue', [bid], {}, options);
  return data;
}

export async function markSent(bid: number) {
  const { data } = await mutate<number>('mark_sent', [bid]);
  return data;
}

export async function advanceProject(pid: number, newState: string, reason?: string) {
  const { data } = await mutate<number>('advance_project', reason === undefined ? [pid, newState] : [pid, newState, reason]);
  return data;
}

export async function setAllocations(pid: number, values: Record<string, string>) {
  const { data } = await mutate<void>('set_allocations', [pid, values]);
  return data;
}

export async function addExpense(
  pid: number,
  category: string,
  date: string,
  description: string,
  value: string | Decimal,
  reference = '',
  commitmentId?: number,
  idempotencyKey?: string
) {
  const args: unknown[] = [pid, category, date, description, value.toString(), reference];
  if (commitmentId !== undefined) args.push(commitmentId);
  const { data } = await mutate<number>('add_expense', args, {}, { idempotencyKey });
  return data;
}

export async function reviewExpense(pid: number, eid: number, decision: 'aprobado' | 'rechazado', reason: string) {
  const { data } = await mutate<Pick<Expense, 'id' | 'review_status' | 'reviewed_by' | 'reviewed_at' | 'review_reason'>>('review_expense', [pid, eid, decision, reason]);
  return data;
}

export async function voidExpense(pid: number, eid: number, reason: string) {
  const { data } = await mutate<void>('void_expense', [pid, eid, reason]);
  return data;
}

export async function addCommitment(
  pid: number,
  category: string,
  description: string,
  value: string | Decimal,
  idempotencyKey?: string
) {
  const { data } = await mutate<number>('add_commitment', [
    pid,
    category,
    description,
    value.toString(),
  ], {}, { idempotencyKey });
  return data;
}

export async function closeCommitment(pid: number, cid: number, reason: string) {
  const { data } = await mutate<void>('close_commitment', [pid, cid, reason]);
  return data;
}

export async function saveContact(
  kind: 'Cliente' | 'Proveedor',
  code: string,
  name: string,
  taxId = '',
  email = '',
  phone = '',
  address = '',
  active = true,
  cid?: number
) {
  const args: unknown[] = [kind, code, name, taxId, email, phone, address, active];
  if (cid !== undefined) args.push(cid);
  const { data } = await mutate<number>('save_contact', args);
  return data;
}

export async function setSupplier(rid: number, cid: number) {
  const { data } = await mutate<void>('set_supplier', [rid, cid]);
  return data;
}

export async function saveCompany(name: string, taxId = '', email = '', phone = '', address = '') {
  const { data } = await mutate<void>('save_company', [name, taxId, email, phone, address]);
  return data;
}

export async function createAccount(name: string, password: string, role: UserRole) {
  const { data } = await mutate<void>('create_account', [name, password, role]);
  return data;
}

export async function blockAccount(name: string) {
  const { data } = await mutate<void>('block_account', [name]);
  return data;
}

export async function unblockAccount(name: string) {
  const { data } = await mutate<void>('unblock_account', [name]);
  return data;
}

export async function loadDemo() {
  const { data } = await mutate<void>('load_demo', []);
  return data;
}

export async function backup(): Promise<Uint8Array> {
  const { data } = await call<Uint8Array>('backup', []);
  return data;
}

export async function getIpBlocks() {
  const { data } = await call<IpBlock[]>('ip_blocks', []);
  return data;
}

export async function blockIp(ip: string) {
  const { data } = await mutate<void>('block_ip', [ip]);
  return data;
}

export async function unblockIp(ip: string) {
  const { data } = await mutate<void>('unblock_ip', [ip]);
  return data;
}

export type WorkerProfile = 'Cargo Mayor' | 'Jefe de Terreno' | 'Administrador';
export type WorkerAction =
  'approve' | 'reject' | 'revoke' | 'disable' | 'enable' | 'role' | 'revoke_sessions';
export interface WorkerRecord {
  id: number;
  rut: string;
  state: 'authorized' | 'revoked' | 'pending' | 'rejected' | 'active' | 'disabled';
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  expires: number;
  invitation_active: boolean;
  created_at?: string;
  account: string | null;
  role: WorkerProfile | null;
}
export async function registerWorker(fields: {
  rut: string;
  first_name: string;
  last_name: string;
  email: string;
  password: string;
}) {
  const { data } = await request<{ message: string }>('/register', {
    method: 'POST',
    body: JSON.stringify(fields),
  });
  return data;
}
export async function getWorkerRecords() {
  return (await call<WorkerRecord[]>('worker_records', [])).data;
}
export async function reviewWorker(id: number, action: WorkerAction, role?: WorkerProfile) {
  return (await mutate('review_worker', role ? [id, action, role] : [id, action])).data;
}

export async function hasInstallationOwner() {
  return (await call<boolean>('has_installation_owner', [])).data;
}

export interface ProjectAssignment {
  worker_id: number;
  first_name: string;
  last_name: string;
  assigned: 0 | 1;
}

export async function getProjectAssignments(pid: number) {
  const { data, headers } = await call<ProjectAssignment[]>('project_assignments', [pid]);
  return { rows: data, revision: headers.get('X-SEFEL-Revision') };
}

export async function setProjectAssignment(
  pid: number,
  workerId: number,
  assigned: boolean,
  revision: string
) {
  return (
    await mutate<boolean>(
      'set_project_assignment',
      [pid, workerId, assigned],
      {},
      { ifMatch: revision }
    )
  ).data;
}

type MetricBlock<Fields> = ({ status: 'available' } & Fields) | {
  status: 'unavailable';
  reason?: string;
};

interface SystemMetrics {
  service: MetricBlock<{ version: string; engine: string }>;
  database: MetricBlock<{ users: number; locked_accounts: number; pending_workers: number; audit_revision: number }>;
  sessions: MetricBlock<{ active_sessions: number; blocked_ips: number }>;
  backup: MetricBlock<{ modified_epoch: number; sha256_present: boolean }>;
  host_resources: { status: 'unavailable'; reason?: string };
}

export async function getSystemMetrics() {
  return (await call<SystemMetrics>('system_metrics')).data;
}

interface SessionPolicy {
  idle_seconds: number;
  min_idle_seconds: number;
  max_idle_seconds: number;
  absolute_seconds: number;
}

interface ActiveSession {
  session_id: string;
  account: string;
  last_activity: number | null;
  device: string | null;
}

export async function getSessionPolicy() {
  const { data, headers } = await call<SessionPolicy>('session_policy');
  return { value: data, revision: headers.get('X-SEFEL-Revision') };
}

export async function getActiveSessions() {
  const { data, headers } = await call<ActiveSession[]>('active_sessions');
  return { rows: data, revision: headers.get('X-SEFEL-Revision') };
}

export async function setSessionPolicy(idleSeconds: number, revision: string) {
  await mutate('set_session_policy', [idleSeconds], {}, { ifMatch: revision });
}

export async function revokeSession(sessionId: string, revision: string) {
  await mutate('revoke_session', [sessionId], {}, { ifMatch: revision });
}

export type ImportCatalog = 'recursos' | 'apu' | 'partidas';
export type ImportFormat = 'csv' | 'xlsx';
export interface ImportPreview { rows?: unknown[]; groups?: unknown[]; errors: { row: number; message: string }[]; sha256: string }
export interface ImportResult { created: unknown[]; errors: { row: number; message: string }[] }

export async function catalogTemplate(catalog: ImportCatalog, format: ImportFormat) {
  const result = await request<ArrayBuffer>(`/catalog/import/${catalog}/${format}/template`, { method: 'GET', binaryResponse: true });
  return new Uint8Array(result.data);
}
export async function previewCatalogImport(catalog: ImportCatalog, format: ImportFormat, content: ArrayBuffer) {
  const result = await request<ImportPreview>(`/catalog/import/${catalog}/${format}/preview`, { method: 'POST', body: content, headers: { 'Content-Type': 'application/octet-stream' } });
  return { preview: result.data, revision: result.headers.get('X-SEFEL-Revision') };
}
export async function confirmCatalogImport(catalog: ImportCatalog, format: ImportFormat, content: ArrayBuffer, digest: string, revision: string) {
  const result = await request<ImportResult>(`/catalog/import/${catalog}/${format}/confirm`, { method: 'POST', body: content, ifMatch: revision, headers: { 'Content-Type': 'application/octet-stream', 'X-SEFEL-Import-SHA256': digest, 'X-SEFEL-User-Activity': '1' } });
  return result.data;
}

export async function requireFinancialIdempotency(): Promise<void> {
  try {
    const { data } = await call<unknown>('client_capabilities');
    if (Array.isArray(data) && data.includes('financial-idempotency-v1')) return;
  } catch (error) {
    if (!(error instanceof APIError) || error.status !== 404) throw error;
  }
  throw new APIError(0, 'El servidor no acredita protección contra duplicados. Actualice el servidor antes de registrar movimientos.', 'GET', 'INCOMPATIBLE');
}

export async function issuePasswordReset(workerId: number) {
  return (await mutate<{ code: string; expires_at: number }>('issue_password_reset', [workerId])).data;
}
export async function redeemPasswordReset(code: string, newPassword: string) {
  return (await request<{ reset: boolean }>('/password-reset', { method: 'POST', body: JSON.stringify({ code, new_password: newPassword }) })).data;
}

export interface ProjectProgressLine { line_id: number; entry_id: number | null; code: string; name: string; unit: string; progress: Decimal | null; observation: string | null; created_at: string | null }
export interface ProjectProgress { overall: Decimal | null; lines: ProjectProgressLine[] }
export async function getProjectProgress(projectId: number) {
  const { data, headers } = await call<ProjectProgress>('project_progress', [projectId]);
  return { progress: data, revision: headers.get('X-SEFEL-Revision') };
}
export interface ProjectProgressEntry { id: number; budget_line_id: number; code: string; name: string; progress: Decimal; observation: string; created_at: string }
export async function getProjectProgressHistory(projectId: number, beforeId?: number) {
  return (await call<ProjectProgressEntry[]>('project_progress_history', [projectId], { before_id: beforeId ?? null, limit: 50 })).data;
}
export async function addProjectProgress(projectId: number, lineId: number, progress: string, observation: string, revision: string) {
  return (await mutate<number>('add_project_progress', [projectId, lineId, progress, observation], {}, { ifMatch: revision })).data;
}

export interface GlobalSearchResult { kind: 'resource' | 'item' | 'apu' | 'budget' | 'contact' | 'project'; id: number; code: string; name: string; contact_kind?: 'Cliente' | 'Proveedor' }
export async function globalSearch(term: string) {
  return (await call<GlobalSearchResult[]>('global_search', [term])).data;
}

export interface ProjectLogEntry { id: number; project_id: number; author: string; created_at: string; body: string }
export async function getProjectLog(projectId: number, beforeId?: number) {
  const { data, headers } = await call<ProjectLogEntry[]>('project_log', [projectId], { before_id: beforeId ?? null, limit: 50 });
  return { rows: data, revision: headers.get('X-SEFEL-Revision') };
}
export async function addProjectLogEntry(projectId: number, body: string, revision: string) {
  return (await mutate<number>('add_project_log_entry', [projectId, body], {}, { ifMatch: revision })).data;
}

export interface ProjectAttachment { id: number; file_name: string; media_type: string; size_bytes: number; sha256: string; uploader: string; created_at: string }
function attachmentPath(pid: number, expenseId?: number) {
  return `/projects/${pid}/${expenseId === undefined ? 'documents' : `expenses/${expenseId}/receipts`}`;
}
export async function listProjectAttachments(pid: number, expenseId?: number) {
  return (await request<ProjectAttachment[]>(attachmentPath(pid, expenseId), { method: 'GET' })).data;
}
export async function uploadProjectAttachment(pid: number, file: File, expenseId?: number) {
  if (file.size < 1 || file.size > 10_000_000) throw new Error('El archivo debe tener contenido y pesar como máximo 10 MB.');
  return (await request<{ id: number }>(attachmentPath(pid, expenseId), { method: 'POST', body: await file.arrayBuffer(), headers: { 'Content-Type': 'application/octet-stream', 'X-SEFEL-Filename': encodeURIComponent(file.name), 'X-SEFEL-User-Activity': '1' } })).data;
}
export async function downloadProjectAttachment(pid: number, attachment: ProjectAttachment, expenseId?: number) {
  const result = await request<ArrayBuffer>(`${attachmentPath(pid, expenseId)}/${attachment.id}`, { method: 'GET', binaryResponse: true });
  const bytes = new Uint8Array(result.data);
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))).map(value => value.toString(16).padStart(2, '0')).join('');
  if (bytes.byteLength !== attachment.size_bytes || hash !== attachment.sha256) throw new Error('No se pudo verificar la integridad del archivo.');
  return bytes;
}

export interface SupplierOffer { id: number; supplier_id: number; supplier_name: string; sku: string; source: string; observed_on: string; package_quantity: string; package_unit: string; published_price: string; currency: string; price_basis: string; terms: string; status: string; normalized_price: string | null; target_unit: string; catalog_price: string | null; comparison_key: string[] | null }
export interface SupplierOfferImpact { current_master_price: Decimal | string; candidate_unit_price: Decimal | string; delta: Decimal | string; affected_apus: { id: number; code: string; name: string }[]; affected_draft_budgets: { id: number; code: string; project: string }[]; issued_budgets_modified: number }
export interface SupplierPriceChange { id: number; old_price: string; new_price: string; old_unit: string; new_unit: string; supplier_name: string; source: string; reason: string; changed_at: string; changed_by: string }
export async function getSupplierOffers(resourceId: number) { const { data, headers } = await call<SupplierOffer[]>('supplier_offers', [resourceId]); return { rows: data, revision: headers.get('X-SEFEL-Revision') }; }
export async function recordSupplierOffer(args: unknown[], revision: string) { return (await mutate<number>('record_supplier_offer', args, {}, { ifMatch: revision })).data; }
export async function getSupplierOfferImpact(resourceId: number, offerId: number) { const { data, headers } = await call<SupplierOfferImpact>('supplier_offer_impact', [resourceId, offerId]); return { impact: data, revision: headers.get('X-SEFEL-Revision') }; }
export async function applySupplierOffer(resourceId: number, offerId: number, unit: string, current: string, reason: string, revision: string) { return (await mutate<number>('apply_supplier_offer', [resourceId, offerId, unit, current, reason], {}, { ifMatch: revision })).data; }
export async function getSupplierPriceChanges(resourceId: number) { return (await call<SupplierPriceChange[]>('resource_price_changes', [resourceId])).data; }
export async function createBudgetRevision(sourceId: number, date: string, revision: number) {
  if (!Number.isSafeInteger(sourceId) || sourceId <= 0 || !Number.isSafeInteger(revision) || revision < 0) throw new Error('Se requiere un presupuesto y una revisión global válidos.');
  const { data } = await mutate<number>('create_budget_revision', [sourceId, date], {}, { ifMatch: revision });
  if (!Number.isSafeInteger(data) || data <= 0) throw new Error('No se pudo identificar el borrador creado. Revise la lista antes de reintentar.');
  return data;
}
export interface BudgetRevisionEntry { id: number; code: string; date: string; status: string; parent_id: number | null; created_at: string | null; created_by: string | null; issued_at: string | null }
export async function getBudgetRevisionHistory(sourceId: number) { return (await call<BudgetRevisionEntry[]>('budget_revision_history', [sourceId])).data; }
