// API Types for SEFEL 2.0
// Generated from API-CONTRACT.md and DATABASE-SCHEMA.md
// DO NOT EDIT MANUALLY - Regenerate when contract changes

import type { Decimal } from 'decimal.js';

// ============================================
// Wire Format Types
// ============================================

/** Wire format for Decimal values: { "$decimal": "12345.67" } */
export interface WireDecimal {
  $decimal: string;
}

/** Wire format for binary data (PDF): { "$bytes": "base64string" } */
export interface WireBytes {
  $bytes: string;
}

export interface WireRecord {
  [key: string]: WireValue;
}

/** Union type for wire-encoded values */
export type WireValue =
  string | number | boolean | null | WireDecimal | WireBytes | WireValue[] | WireRecord;

// ============================================
// Authentication Types
// ============================================

export interface LoginRequest {
  name: string;
  password: string;
}

export interface LoginResponse {
  token: string;
  account: string;
  expires_in: number;
}

export type UserRole =
  'Administrador principal' | 'Administrador' | 'Cargo Mayor' | 'Jefe de Terreno';

export interface Account {
  name: string;
  role: UserRole;
  failures: number;
  locked_until: number;
}

// ============================================
// Business Entity Types
// ============================================

export interface Resource {
  id: number;
  code: string;
  name: string;
  category: 'Material' | 'Mano de obra' | 'Equipo' | 'Herramienta';
  unit: string;
  price: Decimal | string;
  active: 0 | 1;
  supplier_id: number | null;
}

export interface Contact {
  id: number;
  kind: 'Cliente' | 'Proveedor';
  code: string;
  name: string;
  tax_id: string;
  email: string;
  phone: string;
  address: string;
  active: 0 | 1;
}

export interface Item {
  id: number;
  code: string;
  name: string;
  description: string;
  unit: string;
  active: 0 | 1;
  apu_id: number | null;
  apu_count: number;
}

export interface APU {
  id: number;
  code: string;
  name: string;
  unit: string;
  active: 0 | 1;
}

export interface APUComponent {
  id: number;
  code: string;
  name: string;
  category: string;
  unit: string;
  consumption: Decimal | string;
  price: Decimal | string;
  partial: Decimal | string;
  active: 0 | 1;
  apu_code: string;
  apu_name: string;
}

export interface APUBreakdownRow extends APUComponent {}

export interface BudgetSummary {
  id: number;
  code: string;
  date: string;
  project: string;
  client: string;
  status: 'En elaboración' | 'Emitido';
  total: Decimal | string;
}

export interface Budget {
  id: number;
  code: string;
  date: string;
  project: string;
  client: string;
  status: 'En elaboración' | 'Emitido';
  issued_at: string | null;
  client_id: number | null;
  client_snapshot: Record<string, unknown>;
}

export interface BudgetLine {
  id: number;
  budget_id: number;
  item_id: number;
  code: string;
  name: string;
  unit: string;
  quantity: Decimal | string;
  unit_price: Decimal | string;
  breakdown: string;
  subtotal: Decimal | string;
}

export interface Project {
  id: number;
  budget_id: number | null;
  code: string;
  project: string;
  client: string;
  state:
    'Sin presupuesto' | 'En elaboración' | 'Enviado a cliente' | 'Proyecto Aprobado' | 'Proyecto en Ejecución' | 'Proyecto Finalizado';
  project_code: string;
  updated_at: string;
}

export interface CostSummaryRow {
  category: 'Material' | 'Mano de obra' | 'Equipo' | 'Herramienta';
  planned: Decimal | string;
  actual: Decimal | string;
  balance: Decimal | string;
  committed: Decimal | string;
  available: Decimal | string;
}

export interface Expense {
  id: number;
  project_id: number;
  category: 'Material' | 'Mano de obra' | 'Equipo' | 'Herramienta';
  date: string;
  description: string;
  reference: string;
  amount: Decimal | string;
  account: string;
  created_at: string;
  void_reason: string | null;
  voided_at: string | null;
  review_status?: 'registrado' | 'pendiente' | 'aprobado' | 'rechazado' | 'anulado';
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  review_reason?: string | null;
}

export interface Commitment {
  id: number;
  project_id: number;
  category: 'Material' | 'Mano de obra' | 'Equipo' | 'Herramienta';
  description: string;
  amount: Decimal | string;
  account: string;
  created_at: string;
  closed_reason: string | null;
  closed_at: string | null;
  paid: Decimal | string;
  outstanding: Decimal | string;
}

export interface Company {
  name: string;
  tax_id: string;
  email: string;
  phone: string;
  address: string;
}

export interface SecurityEvent {
  id: number;
  at: string;
  account: string;
  device: string;
  origin: string;
  app: string;
  event: string;
  result: string;
  detail: string;
}

export interface CustomerDocument {
  budget_id: number;
  content: Uint8Array;
  sha256: string;
  created_at: string;
}

export interface IpBlock {
  ip: string;
  failures: number;
  until: number;
}

// ============================================
// API Request/Response Types
// ============================================

export interface CallRequest {
  method: string;
  args: unknown[];
  kwargs: Record<string, unknown>;
}

export interface CallResponse<T = unknown> {
  data: T;
  revision: number;
}

export interface HealthResponse {
  service: string;
  version: string;
}

export interface AllowedResponse {
  allowed: boolean;
}

export interface RoleResponse {
  role: UserRole;
}

export interface RevisionResponse {
  revision: number;
}

export interface DocumentBytesResponse {
  $bytes: string;
}

// ============================================
// Helper Types
// ============================================

/** Permission flags based on RC5 roles */
export interface Permissions {
  security: boolean;
  business: boolean;
  catalog: boolean;
  backup: boolean;
  company: boolean;
}

/** Map role to permissions */
export function getPermissionsForRole(role: UserRole): Permissions {
  switch (role) {
    case 'Administrador principal':
      return { security: true, business: true, catalog: true, backup: true, company: true };
    case 'Administrador':
      return { security: true, business: false, catalog: false, backup: false, company: false };
    case 'Cargo Mayor':
      return { security: false, business: true, catalog: true, backup: true, company: true };
    case 'Jefe de Terreno':
      return { security: false, business: true, catalog: false, backup: false, company: false };
  }
}

/** Check if a role has a specific permission */
export function hasPermission(role: UserRole, permission: keyof Permissions): boolean {
  return getPermissionsForRole(role)[permission];
}
