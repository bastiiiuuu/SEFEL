import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import * as api from '../services/api';
import type { UserRole } from '../types/api';
import type { Decimal } from 'decimal.js';
import { activeNewestFirst } from '../utils/catalogOrder';

// Query keys
export const queryKeys = {
  resources: (search?: string, category?: string) =>
    ['resources', search ?? '', category ?? ''] as const,
  contacts: (kind: 'Cliente' | 'Proveedor', search?: string) =>
    ['contacts', kind, search ?? ''] as const,
  items: () => ['items'] as const,
  itemApus: (iid: number) => ['item_apus', iid] as const,
  itemCost: (iid: number) => ['item_cost', iid] as const,
  apus: () => ['apus'] as const,
  apuBreakdown: (aid: number) => ['apu_breakdown', aid] as const,
  apuCost: (aid: number) => ['apu_cost', aid] as const,
  budgets: () => ['budgets'] as const,
  budget: (bid: number) => ['budget', bid] as const,
  budgetLines: (bid: number) => ['budget_lines', bid] as const,
  budgetTotal: (bid: number) => ['budget_total', bid] as const,
  projects: () => ['projects'] as const,
  costSummary: (pid: number) => ['cost_summary', pid] as const,
  expenses: (pid: number) => ['expenses', pid] as const,
  commitments: (pid: number) => ['commitments', pid] as const,
  company: () => ['company'] as const,
  accounts: () => ['accounts'] as const,
  securityEvents: () => ['security_events'] as const,
  ipBlocks: () => ['ip_blocks'] as const,
  role: () => ['role'] as const,
  allowed: (permission: string) => ['allowed', permission] as const,
};

// ============================================
// Resources Hooks
// ============================================

export function useResources(search?: string, category?: string) {
  return useQuery({
    queryKey: queryKeys.resources(search, category),
    queryFn: () => api.getResources(search, category),
    select: activeNewestFirst,
  });
}

export function useSaveResource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      code: string;
      name: string;
      category: string;
      unit: string;
      price: string | Decimal;
      active?: boolean;
      rid?: number;
      supplierId?: number;
    }) =>
      api.saveResource(
        params.code,
        params.name,
        params.category,
        params.unit,
        params.price,
        params.active ?? true,
        params.rid,
        params.supplierId
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['resources'] });
    },
  });
}

export function useSetSupplier() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { rid: number; cid: number }) => api.setSupplier(params.rid, params.cid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['resources'] });
    },
  });
}

// ============================================
// Contacts Hooks
// ============================================

export function useContacts(kind: 'Cliente' | 'Proveedor', search?: string) {
  return useQuery({
    queryKey: queryKeys.contacts(kind, search),
    queryFn: () => api.getContacts(kind, search),
    select: activeNewestFirst,
  });
}

export function useSaveContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      kind: 'Cliente' | 'Proveedor';
      code: string;
      name: string;
      taxId?: string;
      email?: string;
      phone?: string;
      address?: string;
      active?: boolean;
      cid?: number;
    }) =>
      api.saveContact(
        params.kind,
        params.code,
        params.name,
        params.taxId ?? '',
        params.email ?? '',
        params.phone ?? '',
        params.address ?? '',
        params.active ?? true,
        params.cid
      ),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: ['contacts', variables.kind] });
    },
  });
}

// ============================================
// Items Hooks
// ============================================

export function useItems() {
  return useQuery({
    queryKey: queryKeys.items(),
    queryFn: () => api.getItems(),
    select: activeNewestFirst,
  });
}

export function useSaveItem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      code: string;
      name: string;
      description: string;
      unit: string;
      active?: boolean;
      iid?: number;
      createApu?: boolean;
    }) =>
      api.saveItem(
        params.code,
        params.name,
        params.description,
        params.unit,
        params.active ?? true,
        params.iid,
        params.createApu ?? true
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['items'] });
      void queryClient.invalidateQueries({ queryKey: ['apus'] });
    },
  });
}

export function useItemAPUs(iid: number) {
  return useQuery({
    queryKey: queryKeys.itemApus(iid),
    queryFn: () => api.getItemAPUs(iid),
    enabled: iid > 0,
  });
}

export function useItemCost(iid: number) {
  return useQuery({
    queryKey: queryKeys.itemCost(iid),
    queryFn: () => api.getAPUCost(iid),
    enabled: iid > 0,
  });
}

export function useLinkAPU() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { iid: number; aid: number; factor?: string }) =>
      api.linkAPU(params.iid, params.aid, params.factor ?? '1'),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: ['items'] });
      void queryClient.invalidateQueries({ queryKey: queryKeys.itemApus(variables.iid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.itemCost(variables.iid) });
    },
  });
}

export function useUnlinkAPU() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { iid: number; aid: number }) => api.unlinkAPU(params.iid, params.aid),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: ['items'] });
      void queryClient.invalidateQueries({ queryKey: queryKeys.itemApus(variables.iid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.itemCost(variables.iid) });
    },
  });
}

// ============================================
// APU Hooks
// ============================================

export function useAPUs() {
  return useQuery({
    queryKey: queryKeys.apus(),
    queryFn: () => api.getAPUs(),
    select: activeNewestFirst,
  });
}

export function useAPUBreakdown(aid: number) {
  return useQuery({
    queryKey: queryKeys.apuBreakdown(aid),
    queryFn: () => api.getAPUBreakdown(aid),
    enabled: aid > 0,
  });
}

export function useAPUTemplateCost(aid: number) {
  return useQuery({
    queryKey: queryKeys.apuCost(aid),
    queryFn: () => api.getAPUTemplateCost(aid),
    enabled: aid > 0,
  });
}

export function useSaveAPU() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      code: string;
      name: string;
      unit: string;
      active?: boolean;
      aid?: number;
    }) => api.saveAPU(params.code, params.name, params.unit, params.active ?? true, params.aid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['apus'] });
    },
  });
}

export function useSetAPUComponent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { aid: number; rid: number; consumption: string | Decimal }) =>
      api.setAPUComponent(params.aid, params.rid, params.consumption),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.apuBreakdown(variables.aid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.apuCost(variables.aid) });
    },
  });
}

export function useRemoveAPUComponent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { aid: number; rid: number }) =>
      api.removeAPUComponent(params.aid, params.rid),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.apuBreakdown(variables.aid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.apuCost(variables.aid) });
    },
  });
}

// ============================================
// Budgets Hooks
// ============================================

export function useBudgetSummaries() {
  return useQuery({
    queryKey: queryKeys.budgets(),
    queryFn: () => api.getBudgetSummaries(),
  });
}

export function useBudget(bid: number) {
  return useQuery({
    queryKey: queryKeys.budget(bid),
    queryFn: () => api.getBudget(bid),
    enabled: bid > 0,
  });
}

export function useBudgetLines(bid: number, live = false) {
  return useQuery({
    queryKey: queryKeys.budgetLines(bid),
    queryFn: () => api.getLines(bid),
    enabled: bid > 0,
    refetchInterval: live ? 5000 : false,
    refetchOnWindowFocus: live ? 'always' : false,
  });
}

export function useBudgetTotal(bid: number) {
  return useQuery({
    queryKey: queryKeys.budgetTotal(bid),
    queryFn: () => api.getTotalSnapshot(bid),
    enabled: bid > 0,
  });
}

export function useSaveBudget() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      code: string;
      date: string;
      project: string;
      client: string;
      bid?: number;
      clientId?: number;
      revision?: string | number | null;
    }) =>
      api.saveBudget(
        params.code,
        params.date,
        params.project,
        params.client,
        params.bid,
        params.clientId,
        params.revision !== undefined ? { ifMatch: params.revision } : undefined
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
    },
  });
}

export function useAddLine() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      bid: number;
      iid: number;
      quantity: string | Decimal;
      revision?: string | number | null;
    }) =>
      api.addLine(
        params.bid,
        params.iid,
        params.quantity,
        params.revision !== undefined ? { ifMatch: params.revision } : undefined
      ),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.budgetLines(variables.bid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.budgetTotal(variables.bid) });
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
    },
  });
}

export function useRemoveLine() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { bid: number; lid: number; revision?: string | number | null }) =>
      api.removeLine(
        params.bid,
        params.lid,
        params.revision !== undefined ? { ifMatch: params.revision } : undefined
      ),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.budgetLines(variables.bid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.budgetTotal(variables.bid) });
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
    },
  });
}

export function useIssueBudget() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { bid: number; revision: string; validFrom: string; days: number }) =>
      api.issueBudgetWithValidity(params.bid, params.validFrom, params.days, params.revision),
    onSuccess: (_, params) => {
      const bid = params.bid;
      void queryClient.invalidateQueries({ queryKey: queryKeys.budget(bid) });
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });
}

export function useActiveProjectFinancials(enabled = true) {
  return useQuery({
    queryKey: ['active_project_financials'],
    queryFn: () => api.getActiveProjectFinancials(),
    enabled,
    staleTime: 30000,
    refetchInterval: (query) =>
      !enabled || (query.state.error instanceof api.APIError && [401, 403, 404].includes(query.state.error.status))
        ? false
        : 5_000,
  });
}

export function useMarkSent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (bid: number) => api.markSent(bid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });
}

// ============================================
// Projects Hooks
// ============================================

export function useProjects() {
  return useQuery({
    queryKey: queryKeys.projects(),
    queryFn: () => api.getProjects(),
  });
}

export function useCostSummary(pid: number) {
  return useQuery({
    queryKey: queryKeys.costSummary(pid),
    queryFn: () => api.getCostSummary(pid),
    enabled: pid > 0,
  });
}

export function useExpenses(pid: number) {
  return useQuery({
    queryKey: queryKeys.expenses(pid),
    queryFn: () => api.getExpenses(pid),
    enabled: pid > 0,
  });
}

export function useCommitments(pid: number) {
  return useQuery({
    queryKey: queryKeys.commitments(pid),
    queryFn: () => api.getCommitments(pid),
    enabled: pid > 0,
  });
}

export function useAdvanceProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { pid: number; newState: string; reason?: string }) =>
      api.advanceProject(params.pid, params.newState, params.reason),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });
}

export function useSetAllocations() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { pid: number; values: Record<string, string> }) =>
      api.setAllocations(params.pid, params.values),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
    },
  });
}

export function useAddExpense() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      pid: number;
      category: string;
      date: string;
      description: string;
      value: string | Decimal;
      reference?: string;
      commitmentId?: number;
      idempotencyKey?: string;
    }) =>
      api.addExpense(
        params.pid,
        params.category,
        params.date,
        params.description,
        params.value,
        params.reference ?? '',
        params.commitmentId,
        params.idempotencyKey
      ),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.expenses(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.commitments(variables.pid) });
    },
  });
}

export function useReviewExpense() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { pid: number; eid: number; decision: 'aprobado' | 'rechazado'; reason: string }) =>
      api.reviewExpense(params.pid, params.eid, params.decision, params.reason),
    onSettled: (_, __, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.expenses(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.commitments(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: ['active_project_financials'] });
      void queryClient.invalidateQueries({ queryKey: ['atelier', 'cost-summary'] });
    },
  });
}

export function useVoidExpense() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { pid: number; eid: number; reason: string }) =>
      api.voidExpense(params.pid, params.eid, params.reason),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.expenses(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
    },
  });
}

export function useAddCommitment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      pid: number;
      category: string;
      description: string;
      value: string | Decimal;
      idempotencyKey?: string;
    }) => api.addCommitment(params.pid, params.category, params.description, params.value, params.idempotencyKey),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.commitments(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
    },
  });
}

export function useCloseCommitment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { pid: number; cid: number; reason: string }) =>
      api.closeCommitment(params.pid, params.cid, params.reason),
    onSuccess: (_, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.commitments(variables.pid) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.costSummary(variables.pid) });
    },
  });
}

// ============================================
// Company Hooks
// ============================================

export function useCompany() {
  return useQuery({
    queryKey: queryKeys.company(),
    queryFn: () => api.getCompany(),
  });
}

export function useSaveCompany() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: {
      name: string;
      taxId?: string;
      email?: string;
      phone?: string;
      address?: string;
    }) =>
      api.saveCompany(
        params.name,
        params.taxId ?? '',
        params.email ?? '',
        params.phone ?? '',
        params.address ?? ''
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['company'] });
    },
  });
}

// ============================================
// Admin Hooks
// ============================================

export function useAccounts() {
  return useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => api.getAccounts(),
  });
}

export function useCreateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: { name: string; password: string; role: UserRole }) =>
      api.createAccount(params.name, params.password, params.role),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['security_events'] });
    },
  });
}

export function useBlockAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => api.blockAccount(name),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['security_events'] });
    },
  });
}

export function useUnblockAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => api.unblockAccount(name),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['security_events'] });
    },
  });
}

export function useSecurityEvents() {
  return useQuery({
    queryKey: queryKeys.securityEvents(),
    queryFn: () => api.getSecurityEvents(),
  });
}

export function useIpBlocks() {
  return useQuery({
    queryKey: queryKeys.ipBlocks(),
    queryFn: () => api.getIpBlocks(),
  });
}

export function useBlockIp() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ip: string) => api.blockIp(ip),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['ip_blocks'] });
      void queryClient.invalidateQueries({ queryKey: ['security_events'] });
    },
  });
}

export function useUnblockIp() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ip: string) => api.unblockIp(ip),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['ip_blocks'] });
      void queryClient.invalidateQueries({ queryKey: ['security_events'] });
    },
  });
}

// ============================================
// Settings / Demo / Backup Hooks
// ============================================

export function useLoadDemo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.loadDemo(),
    onSuccess: () => {
      void queryClient.invalidateQueries();
    },
  });
}
