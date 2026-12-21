import { RefreshCatalogButton } from '../components/ui/RefreshCatalogButton';
import { useLocation } from 'react-router-dom';
import { ProjectProgressPanel } from './ProjectProgressPanel';
import { ProjectLogPanel } from './ProjectLogPanel';
import { ProjectAttachments } from '../components/ui/ProjectAttachments';
import { ProjectAssignmentsPanel } from './ProjectAssignmentsPanel';
import { ProjectBudgetLinks } from './ProjectBudgetLinks';
import { AssignProjectBudget } from './AssignProjectBudget';
import { FieldBudgetItems } from './FieldBudgetItems';
import { NewProjectForm } from './NewProjectForm';
import { useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../hooks/useAuth';
import { formatMoney } from '../utils/money';
import {
  Plus,
  Eye,
  AlertCircle,
  CheckCircle2,
  X,
  ArrowRight,
  Ban,
  Wallet,
  Receipt,
  FileSpreadsheet,
} from 'lucide-react';
import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Decimal } from 'decimal.js';
import type { EChartsOption } from 'echarts';
import {
  useProjects,
  useContacts,
  useCostSummary,
  useExpenses,
  useCommitments,
  useAdvanceProject,
  useSetAllocations,
  useAddExpense,
  useVoidExpense,
  useReviewExpense,
  useAddCommitment,
  useCloseCommitment,
} from '../hooks/useQueries';
import type { Project, CostSummaryRow, Expense, Commitment } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard } from '../components/ui/GlassCard';
import { GlassChart } from '../components/charts/GlassChart';
import { GlassDialog } from '../components/ui/GlassDialog';
import { Modal } from '../components/ui/Modal';
import { useToast } from '../hooks/useToast';
import * as api from '../services/api';
import { clearFinancialAttempt, financialMarkerKey, newFinancialAttempt, uncertainFinancialResult } from '../services/financialUncertainty';

const projectStateOptions = [
  { value: 'Todos', label: 'Todos los estados' },
  { value: 'Sin presupuesto', label: 'Sin presupuesto' },
  { value: 'En elaboración', label: 'Presupuesto en elaboración' },
  { value: 'Enviado a cliente', label: 'Enviado a cliente' },
  { value: 'Proyecto Aprobado', label: 'Proyecto Aprobado' },
  { value: 'Proyecto en Ejecución', label: 'Proyecto en Ejecución' },
  { value: 'Proyecto Finalizado', label: 'Proyecto Finalizado' },
];

const categoryOptions = [
  { value: 'Material', label: 'Material' },
  { value: 'Mano de obra', label: 'Mano de obra' },
  { value: 'Equipo', label: 'Equipo' },
  { value: 'Herramienta', label: 'Herramienta' },
];

const categories = ['Material', 'Mano de obra', 'Equipo', 'Herramienta'];

function FinancialLoadError({ label, error, retry }: { label: string; error: unknown; retry: () => void }) {
  return <div role="alert" className="mt-4 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-[var(--cx-ink)]">
    <p>No se pudo cargar {label}. {error instanceof Error ? error.message : 'Comprueba la conexión e inténtalo de nuevo.'}</p>
    <button type="button" className="mt-2 underline" onClick={retry}>Reintentar</button>
  </div>;
}

export function ProjectsPage() {
  const user = useAuth().user;
  const owner = user?.role === 'Administrador principal';
  const queryClient = useQueryClient();
  const [newProjectOpen, setNewProjectOpen] = useState(false);
  const { data: projectClients } = useContacts('Cliente');
  const searchLocation = useLocation();
  const initialSearch = (searchLocation.state as { search?: string } | null)?.search ?? '';
  const [searchState, setSearchState] = useState({ location: searchLocation.key, value: initialSearch });
  const search = searchState.location === searchLocation.key ? searchState.value : initialSearch;
  const setSearch = (value: string) => setSearchState({ location: searchLocation.key, value });
  const [stateFilterState, setStateFilterState] = useState({ location: searchLocation.key, value: 'Todos' });
  const stateFilter = stateFilterState.location === searchLocation.key ? stateFilterState.value : 'Todos';
  const setStateFilter = (value: string) => setStateFilterState({ location: searchLocation.key, value });

  const { data: projects, isLoading: loadingProjects, error: projectError } = useProjects();

  // Project Detail Drawer / Modal
  const [selectedProject, setSelectedProject] = useState<Project | null>(null);
  const projectOpener = useRef<HTMLButtonElement>(null);
  const projectPanel = useRef<HTMLDivElement>(null);
  const projectCloseButton = useRef<HTMLButtonElement>(null);
  const projectPanelOpen = selectedProject !== null;

  useLayoutEffect(() => {
    const panel = projectPanel.current;
    if (!projectPanelOpen || !panel) {
      projectOpener.current?.focus();
      return;
    }

    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setSelectedProject(null);
      }
    }

    projectCloseButton.current?.focus();
    panel.addEventListener('keydown', closeOnEscape);
    return () => panel.removeEventListener('keydown', closeOnEscape);
  }, [projectPanelOpen]);
  const [activeTab, setActiveTab] = useState<'costs' | 'expenses' | 'commitments' | 'assignments' | 'log' | 'progress' | 'field-budgets'>(
    'costs'
  );

  // Selected project queries
  const currentPid = selectedProject?.id ?? 0;
  const { data: costSummary, isLoading: loadingCosts, error: costError, refetch: refreshCosts } = useCostSummary(currentPid);
  const { data: expenses, isLoading: loadingExpenses, error: expenseError, refetch: refreshExpenses } = useExpenses(currentPid);
  const { data: commitments, isLoading: loadingCommitments, error: commitmentError, refetch: refreshCommitments } = useCommitments(currentPid);

  // Mutations
  const advanceMutation = useAdvanceProject();
  const allocationsMutation = useSetAllocations();
  const addExpenseMutation = useAddExpense();
  const voidExpenseMutation = useVoidExpense();
  const reviewExpenseMutation = useReviewExpense();
  const [expenseReview, setExpenseReview] = useState<{ id: number; decision: 'aprobado' | 'rechazado' } | null>(null);
  const [expenseReviewReason, setExpenseReviewReason] = useState('');
  const addCommitmentMutation = useAddCommitment();
  const closeCommitmentMutation = useCloseCommitment();

  // Form States inside modal
  const [actionError, setActionError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');
  const [financialError, setFinancialError] = useState('');
  const [financialBusy, setFinancialBusy] = useState(false);
  const [retryAvailable, setRetryAvailable] = useState(false);
  const [pendingSnapshot, setPendingSnapshot] = useState<string | null>(null);
  const [uncertainKind, setUncertainKind] = useState<'expense' | 'commitment' | null>(null);
  const [reviewedRows, setReviewedRows] = useState<Array<{id: number; description: string; amount: string; category: string; account: string; createdAt: string; reference?: string; date?: string}> | null>(null);
  const financialLock = useRef(false);

  const keyFor = (kind: 'expense' | 'commitment') =>
    user && selectedProject ? financialMarkerKey(api.getApiBaseUrl(), user.name, selectedProject.id, kind) : null;

  const openFinancialForm = (kind: 'expense' | 'commitment') => {
    setRetryAvailable(false);
    setPendingSnapshot(null);
    setFinancialError('');
    setReviewedRows(null);
    try {
      const key = keyFor(kind);
      if (!key) throw new Error();
      setUncertainKind(localStorage.getItem(key) !== null ? kind : null);
    } catch {
      setUncertainKind(kind);
      setFinancialError('No se pudo consultar el estado de la operación. Revise los movimientos antes de continuar.');
    }
    if (kind === 'expense') setIsExpenseModalOpen(true);
    else setIsCommitModalOpen(true);
  };

  const reviewFinancial = async (kind: 'expense' | 'commitment') => {
    if (!selectedProject || financialBusy) return;
    setFinancialBusy(true);
    setFinancialError('');
    try {
      const rows: Array<Expense | Commitment> = kind === 'expense' ? await api.getExpenses(selectedProject.id) : await api.getCommitments(selectedProject.id);
      setReviewedRows(rows.map((row) => ({ id: row.id, description: row.description, amount: String(row.amount), category: row.category, account: row.account, createdAt: row.created_at, ...('reference' in row ? {reference: row.reference, date: row.date} : {}) })));
    } catch {
      setFinancialError('No se pudieron consultar los movimientos. No repita el registro hasta revisarlos.');
    } finally { setFinancialBusy(false); }
  };

  const retryFinancial = async (kind: 'expense' | 'commitment') => {
    const key = keyFor(kind);
    const attempt = key ? localStorage.getItem(key) : null;
    const currentSnapshot = JSON.stringify({ server: api.getApiBaseUrl(), account: user?.name, projectId: selectedProject?.id, kind, form: kind === 'expense' ? expenseForm : commitForm });
    if (!selectedProject || !key || !attempt || attempt === '1' || financialLock.current || !pendingSnapshot || currentSnapshot !== pendingSnapshot) {
      setFinancialError('Los datos cambiaron; revise los movimientos antes de intentar otra alta.');
      return;
    }
    financialLock.current = true;
    setFinancialBusy(true);
    setFinancialError('');
    const sessionAtStart = api.getAuthToken();
    try {
      await api.requireFinancialIdempotency();
      if (!sessionAtStart || api.getAuthToken() !== sessionAtStart) throw new Error('La sesión cambió. Revise los movimientos nuevamente.');
      if (kind === 'expense') {
        await addExpenseMutation.mutateAsync({ pid: selectedProject.id, category: expenseForm.category, date: expenseForm.date, description: expenseForm.description.trim(), value: new Decimal(expenseForm.value), reference: expenseForm.reference.trim(), commitmentId: expenseForm.commitmentId ? parseInt(expenseForm.commitmentId, 10) : undefined, idempotencyKey: attempt });
      } else {
        await addCommitmentMutation.mutateAsync({ pid: selectedProject.id, category: commitForm.category, description: commitForm.description.trim(), value: new Decimal(commitForm.value), idempotencyKey: attempt });
      }
      clearFinancialAttempt(localStorage, key);
      setUncertainKind(null);
      setRetryAvailable(false);
      setPendingSnapshot(null);
      setReviewedRows(null);
      setActionSuccess('Operación confirmada sin duplicarla.');
      if (kind === 'expense') setIsExpenseModalOpen(false); else setIsCommitModalOpen(false);
    } catch (error) {
      setFinancialError(`${error instanceof Error ? error.message : 'No fue posible verificar la operación.'} Consulte los movimientos antes de iniciar otra alta.`);
    } finally { financialLock.current = false; setFinancialBusy(false); }
  };

  const acknowledgeFinancial = (kind: 'expense' | 'commitment') => {
    try {
      const key = keyFor(kind);
      if (!key || !reviewedRows || financialBusy) return;
      clearFinancialAttempt(localStorage, key);
      setUncertainKind(null);
      setRetryAvailable(false);
      setPendingSnapshot(null);
      setReviewedRows(null);
      setFinancialError('');
    } catch { setFinancialError('No se pudo registrar la revisión. No vuelva a intentar todavía.'); }
  };

  // Allocations Form
  const [isAllocModalOpen, setIsAllocModalOpen] = useState(false);
  const [allocValues, setAllocValues] = useState<Record<string, string>>({
    Material: '0',
    'Mano de obra': '0',
    Equipo: '0',
    Herramienta: '0',
  });

  // Expense Form
  const [isExpenseModalOpen, setIsExpenseModalOpen] = useState(false);
  const [expenseForm, setExpenseForm] = useState({
    category: 'Material',
    date: new Date().toISOString().split('T')[0],
    description: '',
    value: '',
    reference: '',
    commitmentId: '',
  });

  // Void Expense Form
  const [voidingExpenseId, setVoidingExpenseId] = useState<number | null>(null);
  const [voidReason, setVoidReason] = useState('');

  // Commitment Form
  const [isCommitModalOpen, setIsCommitModalOpen] = useState(false);
  const [commitForm, setCommitForm] = useState({
    category: 'Material',
    description: '',
    value: '',
  });

  // Close Commitment Form
  const [closingCommitmentId, setClosingCommitmentId] = useState<number | null>(null);
  const [closeReason, setCloseReason] = useState('');
  const [reverseOpen, setReverseOpen] = useState(false);
  const [reverseReason, setReverseReason] = useState('');

  const toast = useToast();
  const [confirmDialog, setConfirmDialog] = useState<{
    isOpen: boolean;
    title: string;
    description: string;
    variant?: 'primary' | 'warning' | 'danger' | 'info';
    confirmText?: string;
    onConfirm: () => void | Promise<void>;
  }>({
    isOpen: false,
    title: '',
    description: '',
    onConfirm: () => {},
  });

  const handleAdvanceState = () => {
    if (!selectedProject || !owner) return;
    const currentState = selectedProject.state;
    let nextState = '';
    if (currentState === 'Enviado a cliente') nextState = 'Proyecto Aprobado';
    else if (currentState === 'Proyecto Aprobado') nextState = 'Proyecto en Ejecución';
    else if (currentState === 'Proyecto en Ejecución') nextState = 'Proyecto Finalizado';
    else return;

    setConfirmDialog({
      isOpen: true,
      title: 'Avanzar Estado del Proyecto',
      description: `¿Confirma el avance del proyecto a "${nextState}"? Este cambio actualiza los permisos de imputación y ciclo operativo.`,
      variant: 'primary',
      confirmText: 'Avanzar Estado',
      onConfirm: async () => {
        if (nextState === 'Proyecto Finalizado') {
          setConfirmDialog({
            isOpen: true, title: 'Confirmar cierre del proyecto', variant: 'warning', confirmText: 'Sí, finalizar proyecto',
            description: 'El proyecto quedará finalizado y sus registros serán de solo lectura. Confirma que la obra está terminada y que revisaste sus gastos. Si te equivocas, podrás volver al estado anterior indicando el motivo.',
            onConfirm: async () => { await executeAdvance(); },
          });
          return;
        }
        await executeAdvance();
      },
    });
    async function executeAdvance() {
        if (!selectedProject) return;
        setConfirmDialog((p) => ({ ...p, isOpen: false }));
        setActionError('');
        setActionSuccess('');
        try {
          await advanceMutation.mutateAsync({ pid: selectedProject.id, newState: nextState });
          setSelectedProject({ ...selectedProject, state: nextState as Project['state'] });
          setActionSuccess(`Estado actualizado a: ${nextState}`);
          toast.success(`Estado actualizado a: ${nextState}`, 'Proyecto');
        } catch (err) {
          const msg = err instanceof Error ? err.message : 'Error al cambiar estado.';
          setActionError(msg);
          toast.error(msg, 'Error');
        }
    }
  };

  const reverseStates: Record<string, string> = {
    'Proyecto Finalizado': 'Proyecto en Ejecución',
    'Proyecto en Ejecución': 'Proyecto Aprobado',
    'Proyecto Aprobado': 'Enviado a cliente',
  };
  const handleReverseState = async () => {
    if (!owner || !selectedProject || !reverseStates[selectedProject.state] || reverseReason.trim().length < 3) return;
    const previous = reverseStates[selectedProject.state];
    try {
      await advanceMutation.mutateAsync({ pid: selectedProject.id, newState: previous, reason: reverseReason.trim() });
      setSelectedProject({ ...selectedProject, state: previous as Project['state'] });
      setReverseOpen(false); setReverseReason('');
      toast.success(`Estado corregido a: ${previous}`, 'Proyecto');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'No se pudo corregir el estado. Comprueba la conexión e inténtalo de nuevo.', 'Proyecto');
    }
  };

  const handleSaveAllocations = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject) return;
    setActionError('');

    try {
      await allocationsMutation.mutateAsync({
        pid: selectedProject.id,
        values: allocValues,
      });
      setIsAllocModalOpen(false);
      setActionSuccess('Presupuesto interno asignado correctamente.');
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Error al definir presupuesto interno.');
    }
  };

  const handleAddExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject || financialLock.current || uncertainKind) return;
    setFinancialError('');

    if (!expenseForm.value || isNaN(Number(expenseForm.value)) || Number(expenseForm.value) <= 0) {
      setFinancialError('Ingrese un monto de gasto válido mayor a cero.');
      return;
    }

    const key = keyFor('expense');
    if (!key) return;
    financialLock.current = true;
    let attempt: string;
    const sessionAtStart = api.getAuthToken();
    try {
      if (localStorage.getItem(key) !== null) { setUncertainKind('expense'); financialLock.current = false; return; }
      await api.requireFinancialIdempotency();
      if (!sessionAtStart || api.getAuthToken() !== sessionAtStart) throw new Error('La sesión cambió. Vuelva a abrir el formulario.');
      attempt = newFinancialAttempt(localStorage, key);
    } catch (error) { financialLock.current = false; setFinancialError(error instanceof Error ? error.message : 'No se pudo proteger el registro. No se envió el gasto.'); return; }
    try {
      const commitIdNum = expenseForm.commitmentId
        ? parseInt(expenseForm.commitmentId, 10)
        : undefined;
      await addExpenseMutation.mutateAsync({
        pid: selectedProject.id,
        category: expenseForm.category,
        date: expenseForm.date,
        description: expenseForm.description.trim(),
        value: new Decimal(expenseForm.value),
        reference: expenseForm.reference.trim(),
        commitmentId: commitIdNum,
        idempotencyKey: attempt,
      });
      clearFinancialAttempt(localStorage, key);
      setIsExpenseModalOpen(false);
      setExpenseForm({
        category: 'Material',
        date: new Date().toISOString().split('T')[0],
        description: '',
        value: '',
        reference: '',
        commitmentId: '',
      });
      setActionSuccess(user?.role === 'Jefe de Terreno' ? 'Gasto enviado para revisión.' : 'Gasto real imputado con éxito al proyecto.');
    } catch (err) {
      if (uncertainFinancialResult(err)) {
        setUncertainKind('expense');
        setRetryAvailable(true);
        setPendingSnapshot(JSON.stringify({ server: api.getApiBaseUrl(), account: user?.name, projectId: selectedProject.id, kind: 'expense', form: expenseForm }));
        setFinancialError('No se pudo confirmar el gasto. Consulte los movimientos antes de repetirlo.');
      } else {
        try { clearFinancialAttempt(localStorage, key); }
        catch { setUncertainKind('expense'); }
        setFinancialError(err instanceof Error ? err.message : 'Error al registrar gasto.');
      }
    } finally { financialLock.current = false; }
  };

  const handleExpenseReview = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedProject || !expenseReview || reviewExpenseMutation.isPending) return;
    if (expenseReview.decision === 'rechazado' && !expenseReviewReason.trim()) {
      setActionError('Indique el motivo del rechazo.');
      return;
    }
    setActionError('');
    try {
      await reviewExpenseMutation.mutateAsync({ pid: selectedProject.id, eid: expenseReview.id, decision: expenseReview.decision, reason: expenseReviewReason.trim() });
      setActionSuccess(expenseReview.decision === 'aprobado' ? 'Gasto aprobado.' : 'Gasto rechazado.');
      setExpenseReview(null);
      setExpenseReviewReason('');
    } catch (error) {
      setExpenseReview(null);
      setActionError(`${error instanceof Error ? error.message : 'No se pudo confirmar la revisión.'} Actualice los gastos y verifique su estado antes de volver a intentarlo.`);
    }
  };

  const handleVoidExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject || !voidingExpenseId) return;
    setActionError('');

    if (!voidReason.trim()) {
      setActionError('Debe ingresar un motivo de anulación.');
      return;
    }

    try {
      await voidExpenseMutation.mutateAsync({
        pid: selectedProject.id,
        eid: voidingExpenseId,
        reason: voidReason.trim(),
      });
      setVoidingExpenseId(null);
      setVoidReason('');
      setActionSuccess('Gasto anulado. Se ha restituido el saldo al proyecto.');
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Error al anular gasto.');
    }
  };

  const handleAddCommitment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject || financialLock.current || uncertainKind) return;
    setFinancialError('');

    if (!commitForm.value || isNaN(Number(commitForm.value)) || Number(commitForm.value) <= 0) {
      setFinancialError('Ingrese un monto válido para el compromiso.');
      return;
    }

    const key = keyFor('commitment');
    if (!key) return;
    financialLock.current = true;
    let attempt: string;
    const sessionAtStart = api.getAuthToken();
    try {
      if (localStorage.getItem(key) !== null) { setUncertainKind('commitment'); financialLock.current = false; return; }
      await api.requireFinancialIdempotency();
      if (!sessionAtStart || api.getAuthToken() !== sessionAtStart) throw new Error('La sesión cambió. Vuelva a abrir el formulario.');
      attempt = newFinancialAttempt(localStorage, key);
    } catch (error) { financialLock.current = false; setFinancialError(error instanceof Error ? error.message : 'No se pudo proteger el registro. No se envió el compromiso.'); return; }
    try {
      await addCommitmentMutation.mutateAsync({
        pid: selectedProject.id,
        category: commitForm.category,
        description: commitForm.description.trim(),
        value: new Decimal(commitForm.value),
        idempotencyKey: attempt,
      });
      clearFinancialAttempt(localStorage, key);
      setIsCommitModalOpen(false);
      setCommitForm({ category: 'Material', description: '', value: '' });
      setActionSuccess('Compromiso registrado con éxito.');
    } catch (err) {
      if (uncertainFinancialResult(err)) {
        setUncertainKind('commitment');
        setRetryAvailable(true);
        setPendingSnapshot(JSON.stringify({ server: api.getApiBaseUrl(), account: user?.name, projectId: selectedProject.id, kind: 'commitment', form: commitForm }));
        setFinancialError('No se pudo confirmar el compromiso. Consulte los movimientos antes de repetirlo.');
      } else {
        try { clearFinancialAttempt(localStorage, key); }
        catch { setUncertainKind('commitment'); }
        setFinancialError(err instanceof Error ? err.message : 'Error al registrar compromiso.');
      }
    } finally { financialLock.current = false; }
  };

  const handleCloseCommitment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject || !closingCommitmentId) return;
    setActionError('');

    if (!closeReason.trim()) {
      setActionError('Debe indicar el motivo de cierre.');
      return;
    }

    try {
      await closeCommitmentMutation.mutateAsync({
        pid: selectedProject.id,
        cid: closingCommitmentId,
        reason: closeReason.trim(),
      });
      setClosingCommitmentId(null);
      setCloseReason('');
      setActionSuccess('Compromiso cerrado.');
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Error al cerrar compromiso.');
    }
  };

  const projectList = useMemo(() => {
    return (projects ?? []).filter((p: Project) => {
      const matchesSearch =
        (p.project_code || '').toLowerCase().includes(search.toLowerCase()) ||
        (p.project || '').toLowerCase().includes(search.toLowerCase()) ||
        (p.client || '').toLowerCase().includes(search.toLowerCase());
      const matchesState = stateFilter === 'Todos' || p.state === stateFilter;
      return matchesSearch && matchesState;
    });
  }, [projects, search, stateFilter]);

  // Chart of cost matrix for selected project
  const projectCostChartOption = useMemo<EChartsOption>(() => {
    if (!costSummary || costSummary.length === 0) return {};

    const cats = costSummary.map((r) => r.category);
    const planned = costSummary.map((r) => Number(r.planned) || 0);
    const actual = costSummary.map((r) => Number(r.actual) || 0);
    const committed = costSummary.map((r) => Number(r.committed) || 0);

    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        data: ['Planificado', 'Gasto Real', 'Comprometido'],
        textStyle: { color: '#9CA3AF', fontSize: 11 },
        top: 0,
        right: 10,
      },
      grid: { left: '3%', right: '4%', bottom: '5%', top: '15%', containLabel: true },
      xAxis: {
        type: 'category',
        data: cats,
        axisLabel: { color: '#D1D5DB', fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          color: '#9CA3AF',
          fontSize: 10,
          formatter: (v: number) => `$ ${(v / 1000000).toFixed(1)}M`,
        },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } },
      },
      series: [
        {
          name: 'Planificado',
          type: 'bar',
          data: planned,
          itemStyle: { color: '#3B82F6', borderRadius: [4, 4, 0, 0] },
        },
        {
          name: 'Gasto Real',
          type: 'bar',
          data: actual,
          itemStyle: { color: '#EF4444', borderRadius: [4, 4, 0, 0] },
        },
        {
          name: 'Comprometido',
          type: 'bar',
          data: committed,
          itemStyle: { color: '#F59E0B', borderRadius: [4, 4, 0, 0] },
        },
      ],
    };
  }, [costSummary]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-white">
            Proyectos & Control Financiero
          </h2>
          <p className="mt-0.5 text-xs text-gray-400">
            Control de presupuestos asignados, gastos reales imputados y compromisos vigentes
          </p>
        </div>
        <RefreshCatalogButton queryKey="projects" />
        {(owner || user?.role === 'Cargo Mayor') && <button type="button" onClick={() => setNewProjectOpen(true)} className="rounded bg-red-700 px-4 py-2 text-white">Nuevo proyecto</button>}
      </div>
      <Modal isOpen={newProjectOpen} onClose={() => setNewProjectOpen(false)} title="Nuevo proyecto">
        <NewProjectForm clients={projectClients ?? []} onCancel={() => setNewProjectOpen(false)} onCreate={async (name, clientId) => {
          await api.createProject(name, clientId, await api.getRevision());
          await queryClient.invalidateQueries({ queryKey: ['projects'] });
          setNewProjectOpen(false);
        }} />
      </Modal>

      {projectError && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">
            Error al conectar con la base de datos de proyectos.
          </span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <GlassCard className="p-4">
        <div className="flex flex-col gap-4 sm:flex-row">
          <div className="flex-1">
            <SearchInput
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onClear={() => setSearch('')}
              placeholder="Buscar por código, obra o cliente..."
            />
          </div>
          <div className="w-full sm:w-64">
            <GlassSelect
              options={projectStateOptions}
              value={stateFilter}
              onValueChange={setStateFilter}
            />
          </div>
        </div>
      </GlassCard>

      {/* Projects Table */}
      <GlassCard className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/10 bg-slate-950/80 text-[11px] font-semibold uppercase tracking-wider text-gray-400">
              <tr>
                <th className="px-4 py-3">Código</th>
                <th className="px-4 py-3">Obra / Proyecto</th>
                <th className="px-4 py-3">Cliente</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Última Actualización</th>
                <th className="px-4 py-3 text-center">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--cx-line)]">
              {loadingProjects ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-sm text-gray-400">
                    Cargando proyectos...
                  </td>
                </tr>
              ) : projectError ? null : projectList.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-sm text-gray-400">
                    {search.trim() || stateFilter !== 'Todos'
                      ? 'No hay proyectos que coincidan con los filtros.'
                      : 'No hay proyectos registrados. Cree uno con «Nuevo proyecto» o registre el envío de un presupuesto emitido.'}
                  </td>
                </tr>
              ) : (
                projectList.map((p) => (
                  <tr key={p.id} className="transition-colors hover:bg-white/5">
                    <td className="px-4 py-3 font-mono font-bold text-red-400">
                      {p.project_code || `PRY-${p.id}`}
                    </td>
                    <td className="px-4 py-3 font-semibold text-[var(--cx-ink)]">{p.project}</td>
                    <td className="px-4 py-3 text-gray-400">{p.client}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                          p.state === 'Proyecto Finalizado'
                            ? 'border border-white/10 bg-gray-500/20 text-gray-400'
                            : p.state === 'Proyecto en Ejecución'
                              ? 'border border-blue-500/30 bg-blue-500/20 text-blue-400'
                              : p.state === 'Proyecto Aprobado'
                                ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                                : 'border border-amber-500/30 bg-amber-500/20 text-amber-400'
                        }`}
                      >
                        {p.state}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-gray-400">
                      {p.updated_at ? p.updated_at.split('T')[0] : '-'}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={(event) => {
                          projectOpener.current = event.currentTarget;
                          setSelectedProject(p);
                          setActionError('');
                          setActionSuccess('');
                          setActiveTab('costs');
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-1 text-xs font-medium text-[var(--cx-ink)] transition-colors hover:bg-[var(--cx-glow)]"
                      >
                        <Eye className="h-3.5 w-3.5 text-red-400" />
                        <span>Control Financiero</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>

      {/* Modal / Panel de Control de Proyecto */}
      {selectedProject && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div
            role="dialog"
            aria-labelledby="project-financial-title"
            ref={projectPanel}
            className="glass-card flex max-h-[92vh] w-full max-w-5xl flex-col rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl"
          >
            {/* Header */}
            <div className="flex flex-shrink-0 flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded border border-red-500/30 bg-red-600/20 px-2 py-0.5 font-mono text-xs font-bold text-red-400">
                    {selectedProject.project_code || `PRY-${selectedProject.id}`}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                      selectedProject.state === 'Proyecto Finalizado'
                        ? 'border border-white/10 bg-gray-500/20 text-gray-400'
                        : selectedProject.state === 'Proyecto en Ejecución'
                          ? 'border border-blue-500/30 bg-blue-500/20 text-blue-400'
                          : selectedProject.state === 'Proyecto Aprobado'
                            ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                            : 'border border-amber-500/30 bg-amber-500/20 text-amber-400'
                    }`}
                  >
                    {selectedProject.state}
                  </span>
                  <h3 id="project-financial-title" className="text-base font-bold text-white">
                    {selectedProject.project}
                  </h3>
                </div>
                <p className="mt-1 text-xs text-gray-400">
                  Cliente:{' '}
                  <span className="font-semibold text-[var(--cx-ink)]">{selectedProject.client}</span> ·
                  {selectedProject.budget_id === null ? 'Sin presupuesto base' : `Presupuesto ID: #${selectedProject.budget_id}`}
                </p>
                {(owner || user?.role === 'Cargo Mayor') && selectedProject.budget_id !== null && <ProjectBudgetLinks key={selectedProject.id} projectId={selectedProject.id} baseBudgetId={selectedProject.budget_id} />}
              </div>

              <div className="flex items-center gap-2">
                <ProjectAttachments projectId={selectedProject.id} readOnly={selectedProject.state === 'Proyecto Finalizado'} />
                {owner && ['Enviado a cliente', 'Proyecto Aprobado', 'Proyecto en Ejecución'].includes(selectedProject.state) && (
                  <button
                    onClick={() => {
                      void handleAdvanceState();
                    }}
                    disabled={advanceMutation.isPending}
                    className="flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-3 py-1.5 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
                  >
                    <span>Avanzar Estado</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                )}
                {owner && reverseStates[selectedProject.state] && <button type="button" disabled={advanceMutation.isPending} onClick={() => setReverseOpen(true)} className="rounded-lg border border-[var(--cx-line)] px-3 py-2 text-xs">Corregir estado</button>}
                <button
                  ref={projectCloseButton}
                  type="button"
                  aria-label="Cerrar control financiero"
                  onClick={() => setSelectedProject(null)}
                  className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            {/* Notification messages */}
            {(selectedProject.state === 'Sin presupuesto' || selectedProject.state === 'En elaboración') && <div role="status" className="mt-3 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-3 text-sm text-[var(--cx-ink)]">{selectedProject.budget_id === null ? 'Asigna un presupuesto existente o crea uno seleccionando este proyecto.' : 'El presupuesto base está en elaboración. Emítelo y registra su envío para habilitar el control financiero.'}</div>}
            {(owner || user?.role === 'Cargo Mayor') && selectedProject.state === 'Sin presupuesto' && selectedProject.budget_id === null && <AssignProjectBudget key={selectedProject.id} projectId={selectedProject.id} onAssigned={() => setSelectedProject(null)} />}
            {actionError && (
              <div className="mt-3 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>{actionError}</span>
              </div>
            )}
            {actionSuccess && (
              <div className="mt-3 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
                <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                <span>{actionSuccess}</span>
              </div>
            )}

            {/* Tabs */}
            <div className="mt-4 flex flex-shrink-0 flex-wrap items-center gap-6 border-b border-white/10">
              <button
                onClick={() => setActiveTab('costs')}
                className={`flex items-center gap-2 border-b-2 pb-3 text-xs font-semibold transition-colors ${
                  activeTab === 'costs'
                    ? 'border-red-500 text-red-400'
                    : 'border-transparent text-gray-400 hover:text-gray-200'
                }`}
              >
                <FileSpreadsheet className="h-4 w-4" />
                <span>Matriz de Costos & Saldos</span>
              </button>
              <button
                onClick={() => setActiveTab('expenses')}
                className={`flex items-center gap-2 border-b-2 pb-3 text-xs font-semibold transition-colors ${
                  activeTab === 'expenses'
                    ? 'border-red-500 text-red-400'
                    : 'border-transparent text-gray-400 hover:text-gray-200'
                }`}
              >
                <Receipt className="h-4 w-4" />
                <span>Gastos Reales ({expenses?.length ?? 0})</span>
              </button>
              <button
                onClick={() => setActiveTab('commitments')}
                className={`flex items-center gap-2 border-b-2 pb-3 text-xs font-semibold transition-colors ${
                  activeTab === 'commitments'
                    ? 'border-red-500 text-red-400'
                    : 'border-transparent text-gray-400 hover:text-gray-200'
                }`}
              >
                <Wallet className="h-4 w-4" />
                <span>Compromisos ({commitments?.length ?? 0})</span>
              </button>
              <button type="button" aria-pressed={activeTab === 'progress'} onClick={() => setActiveTab('progress')} className={`border-b-2 pb-3 text-xs font-semibold transition-colors ${activeTab === 'progress' ? 'border-red-500 text-red-400' : 'border-transparent text-gray-400 hover:text-gray-200'}`}>Avance físico</button>
              <button type="button" aria-pressed={activeTab === 'log'} onClick={() => setActiveTab('log')} className={`border-b-2 pb-3 text-xs font-semibold transition-colors ${activeTab === 'log' ? 'border-red-500 text-red-400' : 'border-transparent text-gray-400 hover:text-gray-200'}`}>Bitácora</button>
              {user?.role === 'Jefe de Terreno' && <button type="button" aria-pressed={activeTab === 'field-budgets'} onClick={() => setActiveTab('field-budgets')} className={`border-b-2 pb-3 text-xs font-semibold transition-colors ${activeTab === 'field-budgets' ? 'border-red-500 text-red-400' : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'}`}>Presupuestos autorizados</button>}
              {owner && (
                <button
                  type="button"
                  aria-pressed={activeTab === 'assignments'}
                  onClick={() => setActiveTab('assignments')}
                  className={`border-b-2 pb-3 text-xs font-semibold transition-colors ${activeTab === 'assignments' ? 'border-red-500 text-red-400' : 'border-transparent text-gray-400 hover:text-gray-200'}`}
                >
                  Asignaciones
                </button>
              )}
            </div>

            {activeTab === 'progress' && <div className="min-h-0 flex-1 overflow-y-auto"><ProjectProgressPanel key={currentPid} projectId={currentPid} readOnly={selectedProject?.state === 'Proyecto Finalizado'} /></div>}

            {activeTab === 'log' && <div className="min-h-0 flex-1 overflow-y-auto"><ProjectLogPanel key={currentPid} projectId={currentPid} readOnly={selectedProject?.state === 'Proyecto Finalizado'} /></div>}
            {activeTab === 'field-budgets' && user?.role === 'Jefe de Terreno' && <div className="min-h-0 flex-1 overflow-y-auto"><FieldBudgetItems key={currentPid} projectId={currentPid} baseBudgetId={selectedProject.budget_id} account={user.name} /></div>}

            {owner && activeTab === 'assignments' && (
              <ProjectAssignmentsPanel key={currentPid} projectId={currentPid} />
            )}

            {/* Tab 1: Cost Control Matrix & Chart */}
            {activeTab === 'costs' && selectedProject.budget_id === null && <p className="mt-4 text-sm text-[var(--cx-muted)]">El control de costos estará disponible cuando el proyecto tenga un presupuesto base.</p>}
            {activeTab === 'costs' && selectedProject.budget_id !== null && (costError ? (
              <FinancialLoadError label="el control de costos" error={costError} retry={() => { void refreshCosts(); }} />
            ) : (
              <div className="mt-4 flex flex-1 flex-col space-y-4 overflow-hidden">
                <div className="flex flex-shrink-0 items-center justify-between">
                  <p className="text-xs text-gray-400">
                    Planificado (Asignado) vs Gastos Reales vs Compromisos vs Saldo Disponible
                  </p>
                  <button
                    onClick={() => {
                      if (costSummary) {
                        const vals: Record<string, string> = {};
                        costSummary.forEach((r) => {
                          vals[r.category] = r.planned ? r.planned.toString() : '0';
                        });
                        setAllocValues(vals);
                      }
                      setIsAllocModalOpen(true);
                    }}
                    disabled={selectedProject.state === 'Proyecto Finalizado'}
                    className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-white/10 hover:text-white disabled:opacity-50"
                  >
                    <span>Definir Presupuesto Interno</span>
                  </button>
                </div>

                {/* Comparative Chart */}
                <div className="h-44 flex-shrink-0">
                  <GlassChart
                    option={projectCostChartOption}
                    height={170}
                    loading={loadingCosts}
                    isEmpty={!costSummary || costSummary.length === 0}
                  />
                </div>

                <div className="flex-1 overflow-x-auto rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)]">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                      <tr>
                        <th className="px-3 py-2.5">Categoría</th>
                        <th className="px-3 py-2.5 text-right">Planificado CLP</th>
                        <th className="px-3 py-2.5 text-right">Gasto Real CLP</th>
                        <th className="px-3 py-2.5 text-right">Saldo Bruto CLP</th>
                        <th className="px-3 py-2.5 text-right">Comprometido CLP</th>
                        <th className="px-3 py-2.5 text-right">Disponible CLP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--cx-line)]">
                      {loadingCosts ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center text-gray-400">
                            Cargando matriz de costos...
                          </td>
                        </tr>
                      ) : (
                        (costSummary ?? []).map((row: CostSummaryRow) => {
                          const avail = new Decimal(row.available?.toString() || '0');
                          const isNegative = avail.isNegative();
                          return (
                            <tr key={row.category} className="transition-colors hover:bg-white/5">
                              <td className="px-3 py-3 font-semibold text-[var(--cx-ink)]">
                                {row.category}
                              </td>
                              <td className="whitespace-nowrap px-3 py-3 text-right font-mono tabular-nums text-[var(--cx-muted)]">
                                {formatMoney(row.planned)}
                              </td>
                              <td className="whitespace-nowrap px-3 py-3 text-right font-mono font-medium tabular-nums text-amber-700 dark:text-amber-400">
                                {formatMoney(row.actual)}
                              </td>
                              <td className="whitespace-nowrap px-3 py-3 text-right font-mono tabular-nums text-[var(--cx-muted)]">
                                {formatMoney(row.balance)}
                              </td>
                              <td className="whitespace-nowrap px-3 py-3 text-right font-mono tabular-nums text-indigo-700 dark:text-indigo-400">
                                {formatMoney(row.committed)}
                              </td>
                              <td
                                className={`whitespace-nowrap px-3 py-3 text-right font-mono font-bold tabular-nums ${isNegative ? 'bg-red-500/10 text-red-700 dark:text-red-400' : 'text-emerald-700 dark:text-emerald-400'}`}
                              >
                                {formatMoney(row.available)}
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}

            {/* Tab 2: Expenses */}
            {activeTab === 'expenses' && (
              <div className="mt-4 flex flex-1 flex-col space-y-4 overflow-hidden">
                <div className="flex flex-shrink-0 items-center justify-between">
                  <p className="text-xs text-gray-400">
                    Registro de facturas, compras y mano de obra imputados a este proyecto
                  </p>
                  <button
                    onClick={() => openFinancialForm('expense')}
                    disabled={!!expenseError || ['Enviado a cliente', 'Proyecto Finalizado', 'Sin presupuesto', 'En elaboración'].includes(selectedProject.state)}
                    className="flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-3 py-1.5 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Registrar Gasto Real</span>
                  </button>
                </div>

                <div className="flex-1 overflow-auto rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)]">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                      <tr>
                        <th className="px-3 py-2">Fecha</th>
                        <th className="px-3 py-2">Categoría</th>
                        <th className="px-3 py-2">Descripción</th>
                        <th className="px-3 py-2">Referencia</th>
                        <th className="px-3 py-2 text-right">Monto CLP</th>
                        <th className="px-3 py-2">Usuario</th>
                        <th className="px-3 py-2">Estado</th>
                        <th className="px-3 py-2 text-center">Acción</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--cx-line)]">
                      {expenseError ? (
                        <tr><td colSpan={8}><FinancialLoadError label="los gastos" error={expenseError} retry={() => { void refreshExpenses(); }} /></td></tr>
                      ) : loadingExpenses ? (
                        <tr>
                          <td colSpan={8} className="px-4 py-8 text-center text-gray-400">
                            Cargando gastos...
                          </td>
                        </tr>
                      ) : !expenses || expenses.length === 0 ? (
                        <tr>
                          <td colSpan={8} className="px-4 py-8 text-center text-gray-400">
                            No hay gastos registrados en este proyecto.
                          </td>
                        </tr>
                      ) : (
                        expenses.map((e: Expense) => {
                          const isVoided = Boolean(e.void_reason);
                          const status = e.review_status ?? (isVoided ? 'anulado' : 'registrado');
                          const canReview = selectedProject.state !== 'Proyecto Finalizado' && status === 'pendiente' && (owner || user?.role === 'Cargo Mayor') && user?.name !== e.account;
                          return (
                            <tr
                              key={e.id}
                              className={`transition-colors hover:bg-white/5 ${isVoided ? 'line-through opacity-40' : ''}`}
                            >
                              <td className="px-3 py-2 font-mono text-gray-400">{e.date}</td>
                              <td className="px-3 py-2">
                                <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-gray-300">
                                  {e.category}
                                </span>
                              </td>
                              <td
                                className="max-w-xs truncate px-3 py-2 font-medium text-[var(--cx-ink)]"
                                title={e.description}
                              >
                                {e.description}
                              </td>
                              <td className="px-3 py-2 text-gray-400">{e.reference || '-'}</td>
                              <td className="whitespace-nowrap px-3 py-2 text-right font-mono font-bold tabular-nums text-[var(--cx-ink)]">
                                {formatMoney(e.amount)}
                              </td>
                              <td className="px-3 py-2 text-gray-400">{e.account}</td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] ${status === 'pendiente' ? 'bg-amber-500/20 text-amber-400' : status === 'rechazado' || isVoided ? 'bg-red-500/20 text-red-400' : 'bg-emerald-500/20 text-emerald-400'}`}
                                >
                                  {{ registrado: 'Registrado', pendiente: 'Pendiente', aprobado: 'Aprobado', rechazado: 'Rechazado', anulado: 'Anulado' }[status]}
                                </span>
                              </td>
                              <td className="px-3 py-2 text-center">
                                <ProjectAttachments projectId={selectedProject.id} expenseId={e.id} readOnly={isVoided || selectedProject.state === 'Proyecto Finalizado'} />{' '}
                                {canReview && (['aprobado', 'rechazado'] as const).map((decision) => (
                                  <button key={decision} type="button" className="mr-2 text-[var(--cx-ink)] underline" onClick={() => { setExpenseReviewReason(''); setExpenseReview({ id: e.id, decision }); }}>
                                    {decision === 'aprobado' ? 'Aprobar' : 'Rechazar'}
                                  </button>
                                ))}
                                {!isVoided && status !== 'rechazado' && selectedProject.state !== 'Proyecto Finalizado' && (user?.role !== 'Jefe de Terreno' || (e.account === user.name && status === 'pendiente')) && (
                                  <button
                                    onClick={() => setVoidingExpenseId(e.id)}
                                    className="rounded p-1 text-gray-400 transition-colors hover:bg-white/5 hover:text-red-400"
                                    title="Anular gasto"
                                  >
                                    <Ban className="h-3.5 w-3.5" />
                                  </button>
                                )}
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Tab 3: Commitments */}
            {activeTab === 'commitments' && (
              <div className="mt-4 flex flex-1 flex-col space-y-4 overflow-hidden">
                <div className="flex flex-shrink-0 items-center justify-between">
                  <p className="text-xs text-gray-400">
                    Órdenes de compra y compromisos de pago reservados para este proyecto
                  </p>
                  <button
                    onClick={() => openFinancialForm('commitment')}
                    disabled={!!commitmentError || ['Enviado a cliente', 'Proyecto Finalizado', 'Sin presupuesto', 'En elaboración'].includes(selectedProject.state)}
                    className="flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-3 py-1.5 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Registrar Compromiso</span>
                  </button>
                </div>

                <div className="flex-1 overflow-auto rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)]">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                      <tr>
                        <th className="px-3 py-2">Categoría</th>
                        <th className="px-3 py-2">Descripción</th>
                        <th className="px-3 py-2 text-right">Monto Total CLP</th>
                        <th className="px-3 py-2 text-right">Pagado CLP</th>
                        <th className="px-3 py-2 text-right">Pendiente CLP</th>
                        <th className="px-3 py-2">Estado</th>
                        <th className="px-3 py-2 text-center">Acción</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--cx-line)]">
                      {commitmentError ? (
                        <tr><td colSpan={7}><FinancialLoadError label="los compromisos" error={commitmentError} retry={() => { void refreshCommitments(); }} /></td></tr>
                      ) : loadingCommitments ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center text-gray-400">
                            Cargando compromisos...
                          </td>
                        </tr>
                      ) : !commitments || commitments.length === 0 ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center text-gray-400">
                            No hay compromisos registrados en este proyecto.
                          </td>
                        </tr>
                      ) : (
                        commitments.map((c: Commitment) => {
                          const isClosed = Boolean(c.closed_reason);
                          return (
                            <tr key={c.id} className="transition-colors hover:bg-white/5">
                              <td className="px-3 py-2">
                                <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-gray-300">
                                  {c.category}
                                </span>
                              </td>
                              <td
                                className="max-w-xs truncate px-3 py-2 font-medium text-[var(--cx-ink)]"
                                title={c.description}
                              >
                                {c.description}
                              </td>
                              <td className="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-[var(--cx-muted)]">
                                {formatMoney(c.amount)}
                              </td>
                              <td className="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-emerald-700 dark:text-emerald-400">
                                {formatMoney(c.paid)}
                              </td>
                              <td className="whitespace-nowrap px-3 py-2 text-right font-mono font-bold tabular-nums text-indigo-700 dark:text-indigo-400">
                                {formatMoney(c.outstanding)}
                              </td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] ${isClosed ? 'bg-gray-500/20 text-gray-400' : 'bg-emerald-500/20 text-emerald-400'}`}
                                >
                                  {isClosed ? 'Cerrado' : 'Abierto'}
                                </span>
                              </td>
                              <td className="px-3 py-2 text-center">
                                {!isClosed && selectedProject.state !== 'Proyecto Finalizado' && (
                                  <button
                                    onClick={() => setClosingCommitmentId(c.id)}
                                    className="rounded p-1 text-gray-400 transition-colors hover:bg-white/5 hover:text-red-400"
                                    title="Cerrar compromiso"
                                  >
                                    <Ban className="h-3.5 w-3.5" />
                                  </button>
                                )}
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="mt-4 flex flex-shrink-0 justify-end border-t border-white/10 pt-4">
              <button
                type="button"
                onClick={() => setSelectedProject(null)}
                className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
              >
                Cerrar
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal Asignar Presupuesto Interno */}
      {isAllocModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card w-full max-w-md rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-3">
              <h3 className="text-base font-bold text-white">Definir Presupuesto Interno</h3>
              <button
                onClick={() => setIsAllocModalOpen(false)}
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form
              onSubmit={(e) => {
                void handleSaveAllocations(e);
              }}
              className="space-y-3"
            >
              {categories.map((cat) => (
                <div key={cat}>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                    {cat} CLP:
                  </label>
                  <input
                    type="number"
                    step="1"
                    min="0"
                    value={allocValues[cat] || '0'}
                    onChange={(e) => setAllocValues({ ...allocValues, [cat]: e.target.value })}
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>
              ))}
              <div className="flex justify-end gap-2 border-t border-white/10 pt-3">
                <button
                  type="button"
                  onClick={() => setIsAllocModalOpen(false)}
                  className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={allocationsMutation.isPending}
                  className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
                >
                  {allocationsMutation.isPending ? 'Guardando...' : 'Guardar Presupuesto'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <Modal
        isOpen={isExpenseModalOpen}
        onClose={() => { if (!addExpenseMutation.isPending && !financialBusy) setIsExpenseModalOpen(false); }}
        title="Registrar gasto real"
        size="lg"
        closeOnOverlayClick={false}
        closeOnEscape={!addExpenseMutation.isPending && !financialBusy}
        showCloseButton={!addExpenseMutation.isPending && !financialBusy}
      >
        <form
          onSubmit={(e) => {
            void handleAddExpense(e);
          }}
          className="space-y-4"
        >
          {financialError && <p role="alert" className="text-red-500">{financialError}</p>}
          {uncertainKind === 'expense' && <FinancialReview busy={financialBusy} rows={reviewedRows} onReview={() => void reviewFinancial('expense')} onAcknowledge={() => acknowledgeFinancial('expense')} onRetry={retryAvailable ? () => void retryFinancial('expense') : undefined} />}
          <fieldset disabled={retryAvailable || financialBusy} className="space-y-4">
          <div>
            <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
              Categoría:
            </span>
            <GlassSelect
              options={categoryOptions}
              value={expenseForm.category}
              onValueChange={(val) => setExpenseForm({ ...expenseForm, category: val })}
            />
          </div>
          <div>
            <label
              htmlFor="expense-date"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Fecha del Gasto:
            </label>
            <input
              id="expense-date"
              type="date"
              value={expenseForm.date}
              onChange={(e) => setExpenseForm({ ...expenseForm, date: e.target.value })}
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
          </div>
          <div>
            <label
              htmlFor="expense-desc"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Descripción:
            </label>
            <input
              id="expense-desc"
              type="text"
              value={expenseForm.description}
              onChange={(e) => setExpenseForm({ ...expenseForm, description: e.target.value })}
              placeholder="ej. Compra perfiles de fierro para techumbre"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
          </div>
          <div>
            <label
              htmlFor="expense-val"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Monto CLP:
            </label>
            <input
              id="expense-val"
              type="number"
              step="0.01"
              min="0.01"
              value={expenseForm.value}
              onChange={(e) => setExpenseForm({ ...expenseForm, value: e.target.value })}
              placeholder="ej. 150000"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
          </div>
          <div>
            <label
              htmlFor="expense-ref"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Referencia / N° Factura:
            </label>
            <input
              id="expense-ref"
              type="text"
              value={expenseForm.reference}
              onChange={(e) => setExpenseForm({ ...expenseForm, reference: e.target.value })}
              placeholder="ej. FACT-2026-904"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
            />
          </div>
          </fieldset>
<div className="flex justify-end gap-2 border-t border-[var(--cx-line)] pt-3">
            <button
              type="button"
              onClick={() => setIsExpenseModalOpen(false)}
              disabled={addExpenseMutation.isPending || financialBusy}
              className="rounded-lg border border-[var(--cx-line)] bg-white/5 px-4 py-2 text-xs font-medium text-[var(--cx-muted)] hover:bg-white/10 hover:text-white"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={addExpenseMutation.isPending || financialBusy || uncertainKind !== null}
              className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
            >
              {addExpenseMutation.isPending ? 'Guardando...' : 'Registrar Gasto'}
            </button>
          </div>

        </form>
      </Modal>

      <Modal isOpen={expenseReview !== null} onClose={() => setExpenseReview(null)} title={expenseReview?.decision === 'aprobado' ? 'Aprobar gasto' : 'Rechazar gasto'}>
        <form onSubmit={(event) => { void handleExpenseReview(event); }} className="space-y-4">
          <label htmlFor="expense-review-reason" className="block text-sm">Motivo {expenseReview?.decision === 'rechazado' ? '(obligatorio)' : '(opcional)'}</label>
          <textarea id="expense-review-reason" maxLength={250} required={expenseReview?.decision === 'rechazado'} value={expenseReviewReason} onChange={(event) => setExpenseReviewReason(event.target.value)} className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2 text-[var(--cx-ink)]" />
          <button type="submit" disabled={reviewExpenseMutation.isPending} className="rounded-lg bg-red-700 px-4 py-2 text-white disabled:opacity-50">Confirmar revisión</button>
        </form>
      </Modal>

      {/* Modal Anular Gasto */}
      {voidingExpenseId && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card w-full max-w-sm rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl">
            <h3 className="mb-2 text-sm font-bold text-red-400">
              Anular Gasto #{voidingExpenseId}
            </h3>
            <p className="mb-3 text-xs text-gray-400">
              Indique el motivo de la anulación para el registro de auditoría:
            </p>
            <form
              onSubmit={(e) => {
                void handleVoidExpense(e);
              }}
              className="space-y-3"
            >
              <textarea
                value={voidReason}
                onChange={(e) => setVoidReason(e.target.value)}
                placeholder="ej. Factura duplicada / error de digitación"
                className="h-20 w-full resize-none rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                required
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setVoidingExpenseId(null)}
                  className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={voidExpenseMutation.isPending}
                  className="rounded-lg border border-red-500/40 bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-500"
                >
                  {voidExpenseMutation.isPending ? 'Anulando...' : 'Confirmar Anulación'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Registrar Compromiso */}
      {isCommitModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card w-full max-w-md rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-3">
              <h3 className="text-base font-bold text-white">Registrar Compromiso de Pago</h3>
              <button
                onClick={() => setIsCommitModalOpen(false)}
                disabled={addCommitmentMutation.isPending || financialBusy}
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form
              onSubmit={(e) => {
                void handleAddCommitment(e);
              }}
              className="space-y-4"
            >
              {financialError && <p role="alert" className="text-red-300">{financialError}</p>}
              {uncertainKind === 'commitment' && <FinancialReview busy={financialBusy} rows={reviewedRows} onReview={() => void reviewFinancial('commitment')} onAcknowledge={() => acknowledgeFinancial('commitment')} onRetry={retryAvailable ? () => void retryFinancial('commitment') : undefined} />}
              <fieldset disabled={retryAvailable || financialBusy} className="space-y-4">
              <div>
                <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                  Categoría:
                </span>
                <GlassSelect
                  options={categoryOptions}
                  value={commitForm.category}
                  onValueChange={(val) => setCommitForm({ ...commitForm, category: val })}
                />
              </div>
              <div>
                <label
                  htmlFor="commit-desc"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                >
                  Descripción / OC:
                </label>
                <input
                  id="commit-desc"
                  type="text"
                  value={commitForm.description}
                  onChange={(e) => setCommitForm({ ...commitForm, description: e.target.value })}
                  placeholder="ej. Orden de compra hormigón H-25 a proveedor X"
                  className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  required
                />
              </div>
              <div>
                <label
                  htmlFor="commit-val"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                >
                  Monto Comprometido CLP:
                </label>
                <input
                  id="commit-val"
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={commitForm.value}
                  onChange={(e) => setCommitForm({ ...commitForm, value: e.target.value })}
                  placeholder="ej. 500000"
                  className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  required
                />
              </div>
              </fieldset>
<div className="flex justify-end gap-2 border-t border-white/10 pt-3">
                <button
                  type="button"
                  onClick={() => setIsCommitModalOpen(false)}
                  disabled={addCommitmentMutation.isPending || financialBusy}
                  className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={addCommitmentMutation.isPending || financialBusy || uncertainKind !== null}
                  className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
                >
                  {addCommitmentMutation.isPending ? 'Guardando...' : 'Crear Compromiso'}
                </button>
              </div>

            </form>
          </div>
        </div>
      )}

      {/* Modal Cerrar Compromiso */}
      {closingCommitmentId && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card w-full max-w-sm rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl">
            <h3 className="mb-2 text-sm font-bold text-white">
              Cerrar Compromiso #{closingCommitmentId}
            </h3>
            <p className="mb-3 text-xs text-gray-400">
              Indique el motivo del cierre del saldo remanente:
            </p>
            <form
              onSubmit={(e) => {
                void handleCloseCommitment(e);
              }}
              className="space-y-3"
            >
              <textarea
                value={closeReason}
                onChange={(e) => setCloseReason(e.target.value)}
                placeholder="ej. Orden cumplida en su totalidad / cancelación de pedido"
                className="h-20 w-full resize-none rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                required
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setClosingCommitmentId(null)}
                  className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={closeCommitmentMutation.isPending}
                  className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:from-red-600 hover:to-red-500"
                >
                  {closeCommitmentMutation.isPending ? 'Cerrando...' : 'Confirmar Cierre'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Confirmation GlassDialog */}
      <Modal isOpen={reverseOpen && !!selectedProject} onClose={() => { if (!advanceMutation.isPending) { setReverseOpen(false); setReverseReason(''); } }} title="Corregir estado del proyecto">
        <p>El proyecto volverá a {selectedProject ? reverseStates[selectedProject.state] : ''}. Los registros existentes se conservan.</p>
        <label className="mt-3 block">Motivo de la corrección<textarea value={reverseReason} onChange={event => setReverseReason(event.target.value)} maxLength={500} className="mt-1 block w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2" /></label>
        <button type="button" disabled={advanceMutation.isPending || reverseReason.trim().length < 3} onClick={() => { void handleReverseState(); }} className="mt-3 rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Confirmar corrección</button>
      </Modal>
      <GlassDialog
        isOpen={confirmDialog.isOpen}
        onClose={() => setConfirmDialog((p) => ({ ...p, isOpen: false }))}
        onConfirm={confirmDialog.onConfirm}
        title={confirmDialog.title}
        description={confirmDialog.description}
        variant={confirmDialog.variant}
        confirmText={confirmDialog.confirmText}
      />
    </div>
  );
}

function FinancialReview({ busy, rows, onReview, onAcknowledge, onRetry }: {
  busy: boolean;
  rows: Array<{ id: number; description: string; amount: string; category: string; account: string; createdAt: string; reference?: string; date?: string }> | null;
  onReview: () => void;
  onAcknowledge: () => void;
  onRetry?: () => void;
}) {
  return <section aria-label="Revisión de operación pendiente" className="space-y-3 rounded-lg border border-amber-500/50 p-3 text-sm text-[var(--cx-ink)]">
    <p>Una operación anterior puede haberse registrado. Consulte los movimientos y confirme su revisión antes de intentar otra alta.</p>
    {onRetry && <button type="button" disabled={busy} onClick={onRetry} className="mr-2 rounded border border-[var(--cx-line)] px-3 py-2">Verificar la misma operación</button>}
    <button type="button" disabled={busy} onClick={onReview} className="rounded border border-[var(--cx-line)] px-3 py-2">Consultar movimientos</button>
    {rows && <><ul className="max-h-48 space-y-2 overflow-auto">{rows.map(row => <li key={row.id} className="border-b border-[var(--cx-line)] pb-2">#{row.id} · {row.description} · {formatMoney(row.amount)}<br /><span className="text-xs text-[var(--cx-muted)]">{row.category} · {row.account} · Registrado: {row.createdAt}{row.date ? ` · Fecha: ${row.date}` : ''}{row.reference ? ` · Referencia: ${row.reference}` : ''}</span></li>)}</ul>{rows.length === 0 && <p>No hay movimientos visibles.</p>}<button type="button" onClick={onAcknowledge} className="rounded border border-[var(--cx-line)] px-3 py-2">Ya revisé los movimientos</button></>}
  </section>;
}
