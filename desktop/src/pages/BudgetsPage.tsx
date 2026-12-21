import { QuoteValidityDialog } from './QuoteValidityDialog';
import { DeleteDraftBudgetButton } from '../components/ui/DeleteDraftBudgetButton';
import { ExpiringQuotes } from './ExpiringQuotes';
import { Link, useLocation } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BudgetRevisionHistory } from './BudgetRevisionHistory';
import { formatMoney, formatCubication, formatUnitCost } from '../utils/money';
import {
  Plus,
  Eye,
  FileCheck2,
  Download,
  Trash2,
  X,
  AlertCircle,
  CheckCircle2,
  Send,
  Edit2,
  FileText,
  DollarSign,
  ShieldCheck,
  Check,
  AlertTriangle,
} from 'lucide-react';
import { useState, useMemo, useEffect, useRef, useCallback } from 'react';
import { Decimal } from 'decimal.js';
import { GlassDialog } from '../components/ui/GlassDialog';
import { Modal } from '../components/ui/Modal';
import { useToast } from '../hooks/useToast';
import { RefreshCatalogButton } from '../components/ui/RefreshCatalogButton';
import { onlyActive } from '../utils/catalogOrder';
import { useAuth } from '../hooks/useAuth';
import { uncertainFinancialResult } from '../services/financialUncertainty';
import { exportFile } from '../services/fileExport';
import type { NativeExportResult } from '../services/fileExport';
import { ExportConfirmationDialog } from '../components/ui/ExportConfirmationDialog';
import {
  useBudgetSummaries,
  useBudget,
  useBudgetLines,
  useBudgetTotal,
  useSaveBudget,
  useAddLine,
  useRemoveLine,
  useIssueBudget,
  useMarkSent,
  useContacts,
  useItems,
  useProjects,
} from '../hooks/useQueries';
import * as api from '../services/api';
import type { BudgetSummary, BudgetLine, Item } from '../types/api';
import {
  BudgetConcurrencyManager,
  type BudgetEditingSnapshot,
} from '../services/budgetConcurrency';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard } from '../components/ui/GlassCard';
import { DuplicateBudgetDialog } from './DuplicateBudgetDialog';
import { BudgetSalePricing } from './BudgetSalePricing';
import BudgetPdfPreview from './BudgetPdfPreview';

const statusOptions = [
  { value: 'Todos', label: 'Todos los estados' },
  { value: 'En elaboración', label: 'En elaboración' },
  { value: 'Emitido', label: 'Emitido' },
];

export function BudgetsPage() {
  const { user } = useAuth();
  const createMarkerKey = user ? `sefel_budget_create_pending_${encodeURIComponent(api.getApiBaseUrl())}_${encodeURIComponent(user.name.toLowerCase())}` : null;
  const queryClient = useQueryClient();
  const searchLocation = useLocation();
  const initialSearch = (searchLocation.state as { search?: string } | null)?.search ?? '';
  const [searchState, setSearchState] = useState({ location: searchLocation.key, value: initialSearch });
  const search = searchState.location === searchLocation.key ? searchState.value : initialSearch;
  const setSearch = (value: string) => setSearchState({ location: searchLocation.key, value });
  const [statusFilterState, setStatusFilterState] = useState({ location: searchLocation.key, value: 'Todos' });
  const statusFilter = statusFilterState.location === searchLocation.key ? statusFilterState.value : 'Todos';
  const setStatusFilter = (value: string) => setStatusFilterState({ location: searchLocation.key, value });

  const { data: budgets, isLoading: loadingBudgets, error: budgetError } = useBudgetSummaries();
  const capabilities = useQuery({ queryKey: ['client-capabilities', user?.name], queryFn: api.getClientCapabilities, enabled: !!user, retry: false });
  const [quoteValidityDays, setQuoteValidityDays] = useState('7');
  const { data: clients } = useContacts('Cliente');
  const { data: items } = useItems();
  const { data: projects } = useProjects();
  const [targetProjectId, setTargetProjectId] = useState('');

  // Modal Crear Presupuesto
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [createFormData, setCreateFormData] = useState({
    code: '',
    date: new Date().toISOString().split('T')[0],
    project: '',
    client: '',
    clientId: '',
  });
  const [createError, setCreateError] = useState('');
  const [createSuccess, setCreateSuccess] = useState('');
  const [uncertainCreate, setUncertainCreate] = useState(false);
  const [createBaseline, setCreateBaseline] = useState<number[]>([]);
  const [createCandidates, setCreateCandidates] = useState<BudgetSummary[] | null>(null);

  // Modal Detalle / Edición de Presupuesto
  const [selectedBudgetId, setSelectedBudgetId] = useState<number | null>(null);
  const [saleLocked, setSaleLocked] = useState(false);
  const saleLockedRef = useRef(false);
  const handleSaleLockChange = useCallback((locked: boolean) => {
    saleLockedRef.current = locked;
    setSaleLocked(locked);
  }, []);
  const linkedProject = useQuery({
    queryKey: ['budget-project', selectedBudgetId],
    queryFn: () => api.getBudgetProject(selectedBudgetId ?? 0),
    enabled: selectedBudgetId !== null,
    retry: false,
  });
  const selectedBudgetRef = useRef<number | null>(null);
  const selectionEpochRef = useRef(0);
  const { data: budgetData, refetch: refetchBudget } = useBudget(selectedBudgetId ?? 0);
  const { data: linesData, isLoading: loadingLines, refetch: refetchLines } =
    useBudgetLines(selectedBudgetId ?? 0);
  const { data: totalSnapshot, refetch: refetchTotal } = useBudgetTotal(selectedBudgetId ?? 0);
  const totalAmount = totalSnapshot?.total;

  const budgetDetail = budgetData?.budget ?? null;
  const lines = linesData?.lines ?? [];

  // H09 Concurrencia — Gestor de Fotografía de Edición
  const concurrencyManager = useMemo(() => new BudgetConcurrencyManager(), []);
  const [snapshot, setSnapshot] = useState<BudgetEditingSnapshot | null>(null);
  const snapshotRef = useRef<BudgetEditingSnapshot | null>(null);
  const querySequenceRef = useRef<number>(0);

  useEffect(() => {
    snapshotRef.current = snapshot;
  }, [snapshot]);

  // H09 Concurrencia — Conflicto 409
  const [concurrencyConflict, setConcurrencyConflict] = useState<{
    isOpen: boolean;
    message: string;
  }>({
    isOpen: false,
    message: '',
  });

  const handleSelectBudget = (id: number | null) => {
    if (id !== selectedBudgetRef.current) selectionEpochRef.current += 1;
    selectedBudgetRef.current = id;
    if (id === null) {
      concurrencyManager.closeSession();
      setSnapshot(null);
      setConcurrencyConflict({ isOpen: false, message: '' });
      setSelectedBudgetId(null);
    } else {
      if (selectedBudgetId !== id) {
        concurrencyManager.closeSession();
        setSnapshot(null);
        setConcurrencyConflict({ isOpen: false, message: '' });
      }
      setSelectedBudgetId(id);
      setActionError('');
      setActionSuccess('');
    }
  };

  useEffect(() => {
    if (!selectedBudgetId || !budgetData || !linesData) {
      return;
    }
    querySequenceRef.current += 1;
    const snap = concurrencyManager.updateServerSnapshot(
      selectedBudgetId,
      budgetData,
      linesData,
      querySequenceRef.current
    );
    setSnapshot(snap);
  }, [selectedBudgetId, budgetData, linesData, concurrencyManager]);

  const isRevisionDesynced = snapshot?.status === 'desynced';
  const isMissingRevision = snapshot?.status === 'missing_revision';
  const isTotalDesynced = !!snapshot?.originalRevision && totalSnapshot?.revision !== snapshot.originalRevision;
  const totalRevisionRef = useRef(totalSnapshot?.revision);
  useEffect(() => { totalRevisionRef.current = totalSnapshot?.revision; }, [totalSnapshot?.revision]);
  const isBudgetWriteBlocked =
    !snapshot ||
    (snapshot.status !== 'ready' && snapshot.status !== 'editing') ||
    !snapshot.originalRevision ||
    isTotalDesynced ||
    snapshot.conflictState.hasConflict ||
    !!snapshot.pendingWrite ||
    concurrencyConflict.isOpen;
  const isWriteBlocked = saleLocked || isBudgetWriteBlocked;

  const verifyPostWriteReload = async (budgetId: number, expectedRevision?: string): Promise<boolean> => {
    const selectionEpoch = selectionEpochRef.current;
    try {
      const [resBudget, resLines, resTotal] = await Promise.all([
        refetchBudget(),
        refetchLines(),
        refetchTotal(),
      ]);
      if (selectedBudgetRef.current !== budgetId || selectionEpochRef.current !== selectionEpoch) return false;
      const isCoherent =
        !resBudget.isError &&
        !resLines.isError &&
        !resTotal.isError &&
        resTotal.data != null &&
        !!resBudget.data &&
        !!resLines.data &&
        !!resBudget.data.budget &&
        resBudget.data.budget.id === budgetId &&
        resLines.data.budgetId === budgetId &&
        !!resBudget.data.revision &&
        !!resLines.data.revision &&
        resBudget.data.revision.trim() !== '' &&
        resBudget.data.revision === resLines.data.revision &&
        resTotal.data.revision === resBudget.data.revision &&
        (!expectedRevision || resBudget.data.revision === expectedRevision) &&
        resTotal.data.total != null;

      if (!isCoherent) {
        concurrencyManager.handlePostWriteReloadFailure(
          'La recarga posterior a la escritura no devolvió una fotografía coherente del servidor. Escrituras bloqueadas por seguridad.'
        );
        setSnapshot(concurrencyManager.getSnapshot());
        return false;
      }
      return true;
    } catch {
      if (selectedBudgetRef.current !== budgetId || selectionEpochRef.current !== selectionEpoch) return false;
      concurrencyManager.handlePostWriteReloadFailure(
        'Fallo de comunicación durante la recarga posterior de verificación. Escrituras bloqueadas por seguridad.'
      );
      setSnapshot(concurrencyManager.getSnapshot());
      return false;
    }
  };

  const handleReloadServerData = async () => {
    setConcurrencyConflict({ isOpen: false, message: '' });
    if (selectedBudgetId) {
      const selectionEpoch = selectionEpochRef.current;
      querySequenceRef.current += 1;
      try {
        const [resBudget, resLines, resTotal] = await Promise.all([
          refetchBudget(),
          refetchLines(),
          refetchTotal(),
        ]);
        if (selectedBudgetRef.current !== selectedBudgetId || selectionEpochRef.current !== selectionEpoch) return;
        const isCoherent =
          !resBudget.isError &&
          !resLines.isError &&
          !resTotal.isError &&
          resTotal.data != null &&
          !!resBudget.data &&
          !!resLines.data &&
          !!resBudget.data.budget &&
          resBudget.data.budget.id === selectedBudgetId &&
          resLines.data.budgetId === selectedBudgetId &&
          !!resBudget.data.revision &&
          !!resLines.data.revision &&
          resBudget.data.revision.trim() !== '' &&
          resBudget.data.revision === resLines.data.revision &&
          resTotal.data.revision === resBudget.data.revision &&
          resTotal.data.total != null;

        if (isCoherent && resBudget.data && resLines.data) {
          setEditingLineId(null);
          setEditingQuantity('');
          setSelectedItemId('');
          setLineError('');
          const reconciled = concurrencyManager.reconcileWithServer(
            resBudget.data,
            resLines.data,
            querySequenceRef.current
          );
          setSnapshot(reconciled);
          if (editingBudgetId && resBudget.data.budget) {
            const b = resBudget.data.budget;
            setCreateFormData({
              code: b.code,
              date: b.date,
              project: b.project,
              client: b.client,
              clientId: b.client_id ? String(b.client_id) : '',
            });
          }
          toast.info(
            'Datos del presupuesto actualizados y sincronizados desde el servidor.',
            'Sincronización'
          );
        } else {
          concurrencyManager.handlePostWriteReloadFailure(
            'No se pudo sincronizar una fotografía coherente del servidor. Escrituras bloqueadas por seguridad.'
          );
          setSnapshot(concurrencyManager.getSnapshot());
          toast.error(
            'Error al sincronizar datos del servidor: revisión desincronizada o incompleta.',
            'Error de Recarga'
          );
        }
      } catch {
        if (selectedBudgetRef.current !== selectedBudgetId || selectionEpochRef.current !== selectionEpoch) return;
        concurrencyManager.handlePostWriteReloadFailure(
          'Fallo de comunicación al contactar al servidor durante la recarga.'
        );
        setSnapshot(concurrencyManager.getSnapshot());
        toast.error('Fallo de red al recargar datos del servidor.', 'Error de Red');
      }
    }
  };

  // Form Agregar Línea
  const [selectedItemId, setSelectedItemId] = useState('');
  const [itemSearch, setItemSearch] = useState('');
  const [quantity, setQuantity] = useState('1.0');
  const [lineError, setLineError] = useState('');

  // Inline Line Editing
  const [editingLineId, setEditingLineId] = useState<number | null>(null);
  const [editingQuantity, setEditingQuantity] = useState('');
  const [isUpdatingLine, setIsUpdatingLine] = useState(false);

  // Confirmation Dialog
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

  // Action status
  const [actionError, setActionError] = useState('');
  const [exportResult, setExportResult] = useState<NativeExportResult | null>(null);
  const [isExportDialogOpen, setIsExportDialogOpen] = useState(false);
  const [actionSuccess, setActionSuccess] = useState('');
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);
  const [previewBudgetId, setPreviewBudgetId] = useState<number | null>(null);
  const [editingBudgetId, setEditingBudgetId] = useState<number | null>(null);
  const [isSubmittingBudget, setIsSubmittingBudget] = useState(false);
  const submittingBudgetRef = useRef(false);

  const saveBudgetMutation = useSaveBudget();
  const addLineMutation = useAddLine();
  const removeLineMutation = useRemoveLine();
  const issueMutation = useIssueBudget();
  const markSentMutation = useMarkSent();

  const handleOpenCreate = () => {
    concurrencyManager.discardEditing();
    setSnapshot(concurrencyManager.getSnapshot());
    setEditingBudgetId(null);
    setTargetProjectId('');
    setCreateFormData({
      code: '',
      date: new Date().toISOString().split('T')[0],
      project: '',
      client: '',
      clientId: '',
    });
    setCreateError('');
    setCreateSuccess('');
    setCreateCandidates(null);
    try {
      if (!createMarkerKey) throw new Error();
      const saved = localStorage.getItem(createMarkerKey);
      if (saved !== null) {
        const ids: unknown = JSON.parse(saved);
        if (!Array.isArray(ids) || !ids.every((id) => Number.isSafeInteger(id) && id > 0)) throw new Error();
        setCreateBaseline(ids);
        setUncertainCreate(true);
        setCreateError('El resultado anterior no se confirmó. Consulte los presupuestos antes de volver a crear uno.');
      } else setUncertainCreate(false);
    } catch {
      setUncertainCreate(true);
      setCreateError('No se pudo recuperar el estado del envío. Revise los presupuestos antes de continuar.');
    }
    setIsCreateModalOpen(true);
  };

  const handleOpenEditBudget = () => {
    if (!budgetDetail || !snapshot || isWriteBlocked || (snapshot.status !== 'ready' && snapshot.status !== 'editing')) {
      toast.error(
        'No se puede editar: el presupuesto no dispone de una revisión válida o se encuentra desincronizado.',
        'Concurrencia'
      );
      return;
    }
    concurrencyManager.startEditSession(budgetDetail.id, budgetDetail, lines, snapshot.originalRevision);
    setSnapshot(concurrencyManager.getSnapshot());
    setEditingBudgetId(budgetDetail.id);
    setCreateFormData({
      code: budgetDetail.code,
      date: budgetDetail.date,
      project: budgetDetail.project,
      client: budgetDetail.client,
      clientId: budgetDetail.client_id ? String(budgetDetail.client_id) : '',
    });
    setCreateError('');
    setCreateSuccess('');
    setIsCreateModalOpen(true);
  };

  const handleCloseCreateModal = () => {
    setIsCreateModalOpen(false);
    if (editingBudgetId) {
      concurrencyManager.discardEditing();
      setSnapshot(concurrencyManager.getSnapshot());
    }
    setEditingBudgetId(null);
  };

  const updateFormField = (field: 'date' | 'project' | 'client' | 'clientId', value: string) => {
    setCreateFormData((prev) => {
      const next = { ...prev, [field]: value };
      if (editingBudgetId) {
        concurrencyManager.applyLocalChanges({
          date: next.date,
          project: next.project,
          client: next.client,
          code: next.code,
          client_id: next.clientId ? parseInt(next.clientId, 10) : null,
        });
        setSnapshot(concurrencyManager.getSnapshot());
      }
      return next;
    });
  };

  const handleClientSelectChange = (cid: string) => {
    const matched = clients?.find((c) => String(c.id) === cid);
    const clientName = matched ? matched.name : createFormData.client;
    setCreateFormData((prev) => {
      const next = {
        ...prev,
        clientId: cid,
        client: clientName,
      };
      if (editingBudgetId) {
        concurrencyManager.applyLocalChanges({
          date: next.date,
          project: next.project,
          client: next.client,
          code: next.code,
          client_id: cid ? parseInt(cid, 10) : null,
        });
        setSnapshot(concurrencyManager.getSnapshot());
      }
      return next;
    });
  };

  const handleCreateBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submittingBudgetRef.current || (!editingBudgetId && uncertainCreate)) return;
    setCreateError('');
    setCreateSuccess('');

    if (!createFormData.project.trim()) {
      setCreateError('El nombre del proyecto es obligatorio.');
      return;
    }

    if (editingBudgetId) {
      if (saleLockedRef.current) {
        setCreateError('Termina de revisar el precio de venta antes de guardar el borrador.');
        return;
      }
      const writeCheck = concurrencyManager.validateWrite(editingBudgetId);
      if (!writeCheck.canWrite || !snapshot?.originalRevision || isTotalDesynced) {
        const reason =
          writeCheck.reason ||
          'No se dispone de una revisión válida del servidor para este presupuesto. Recargue los datos.';
        setCreateError(reason);
        toast.error(reason, 'Concurrencia');
        return;
      }
    }

    submittingBudgetRef.current = true;
    setIsSubmittingBudget(true);
    let createSent = false;
    try {
      if (!editingBudgetId) {
        if (!createMarkerKey || localStorage.getItem(createMarkerKey) !== null) throw new Error('No se pudo proteger la creación. Revise los presupuestos.');
        const rows = await api.getBudgetSummaries();
        const ids = rows.map((row) => row.id);
        const saved = JSON.stringify(ids);
        localStorage.setItem(createMarkerKey, saved);
        if (localStorage.getItem(createMarkerKey) !== saved) throw new Error('No se pudo proteger la creación. Revise los presupuestos.');
        setCreateBaseline(ids);
      }
      concurrencyManager.markWritePending(true);
      setSnapshot(concurrencyManager.getSnapshot());

      const clientIdNum = createFormData.clientId
        ? parseInt(createFormData.clientId, 10)
        : undefined;
      createSent = !editingBudgetId;
      const newBid = await saveBudgetMutation.mutateAsync({
        code: editingBudgetId ? createFormData.code.trim() : '',
        date: createFormData.date,
        project: createFormData.project.trim(),
        client: createFormData.client.trim(),
        clientId: clientIdNum,
        bid: editingBudgetId ?? undefined,
        revision: editingBudgetId ? snapshot?.originalRevision : undefined,
      });

      if (!editingBudgetId && createMarkerKey) {
        localStorage.removeItem(createMarkerKey);
        if (localStorage.getItem(createMarkerKey) !== null) throw new Error('No se pudo registrar el resultado de la creación.');
      }

      if (!editingBudgetId && targetProjectId && newBid) {
        try {
          const project = projects?.find((item) => item.id === Number(targetProjectId));
          if (!project) throw new Error('Proyecto no disponible.');
          if (project.budget_id === null) {
            await api.assignProjectBudget(project.id, newBid, await api.getRevision());
          } else {
            await api.linkProjectBudget(project.id, newBid, await api.getRevision());
          }
          await queryClient.invalidateQueries({ queryKey: ['project-budget-links', Number(targetProjectId)] });
          await queryClient.invalidateQueries({ queryKey: ['budget-project', newBid] });
          await queryClient.invalidateQueries({ queryKey: ['projects'] });
        } catch {
          handleCloseCreateModal();
          handleSelectBudget(newBid);
          toast.error('El presupuesto se creó, pero no se pudo asociar. Ábrelo desde Proyectos para vincularlo; no lo crees nuevamente.', 'Asociación pendiente');
          return;
        }
      }

      const confirmation = editingBudgetId ? 'Presupuesto actualizado con éxito.' : targetProjectId ? 'Presupuesto creado y asociado al proyecto.' : 'Presupuesto creado con éxito.';
      setCreateSuccess(confirmation);
      toast.success(confirmation, 'Presupuesto');
      if (editingBudgetId) {
        await verifyPostWriteReload(editingBudgetId);
      }
      handleCloseCreateModal();
      if (newBid) handleSelectBudget(newBid);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error al guardar presupuesto.';
      if (!editingBudgetId && createMarkerKey) {
        if (createSent && uncertainFinancialResult(err)) {
          setUncertainCreate(true);
          setCreateCandidates(null);
          setCreateError('No se confirmó la creación. El presupuesto podría existir: consulte los registros antes de volver a intentarlo.');
          return;
        }
        try {
          localStorage.removeItem(createMarkerKey);
          if (localStorage.getItem(createMarkerKey) !== null) throw new Error();
        } catch {
          setUncertainCreate(true);
          setCreateError('No se pudo registrar el resultado. Revise los presupuestos antes de continuar.');
          return;
        }
      }
      if (
        (err as { status?: number })?.status === 409 ||
        msg.includes('409') ||
        msg.includes('cambió') ||
        msg.includes('conflicto')
      ) {
        concurrencyManager.handleConflict409(undefined, msg);
        setSnapshot(concurrencyManager.getSnapshot());
        setConcurrencyConflict({
          isOpen: true,
          message: msg,
        });
        toast.error('Conflicto 409: El presupuesto fue modificado concurrentemente.', 'Concurrencia');
      } else {
        setCreateError(msg);
      }
    } finally {
      submittingBudgetRef.current = false;
      setIsSubmittingBudget(false);
      concurrencyManager.markWritePending(false);
      setSnapshot(concurrencyManager.getSnapshot());
    }
  };

  const handleAddLine = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saleLockedRef.current) return;
    if (!selectedBudgetId || !selectedItemId) return;
    setLineError('');
    if (isTotalDesynced) {
      setLineError('El total no corresponde a la revisión del presupuesto. Recargue los datos.');
      return;
    }

    const writeCheck = concurrencyManager.validateWrite(selectedBudgetId);
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      const reason =
        writeCheck.reason ||
        'No se dispone de una revisión válida del presupuesto. Recargue los datos antes de agregar partidas.';
      setLineError(reason);
      toast.error(reason, 'Concurrencia');
      return;
    }

    if (!quantity || isNaN(Number(quantity)) || Number(quantity) <= 0) {
      setLineError('Ingrese una cantidad mayor a cero.');
      return;
    }

    try {
      concurrencyManager.markWritePending(true);
      setSnapshot(concurrencyManager.getSnapshot());
      await addLineMutation.mutateAsync({
        bid: selectedBudgetId,
        iid: parseInt(selectedItemId, 10),
        quantity: new Decimal(quantity),
        revision: snapshot.originalRevision,
      });
      setSelectedItemId('');
      setItemSearch('');
      setQuantity('1.0');
      await verifyPostWriteReload(selectedBudgetId);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error al agregar partida al presupuesto.';
      if (
        (err as { status?: number })?.status === 409 ||
        msg.includes('409') ||
        msg.includes('cambió') ||
        msg.includes('conflicto')
      ) {
        concurrencyManager.handleConflict409(undefined, msg);
        setSnapshot(concurrencyManager.getSnapshot());
        setConcurrencyConflict({
          isOpen: true,
          message: msg,
        });
        toast.error('Conflicto 409: El presupuesto fue modificado concurrentemente.', 'Concurrencia');
      } else {
        setLineError(msg);
      }
    } finally {
      concurrencyManager.markWritePending(false);
      setSnapshot(concurrencyManager.getSnapshot());
    }
  };

  const handleRemoveLine = async (lid: number) => {
    if (saleLockedRef.current) return;
    if (!selectedBudgetId) return;
    if (isTotalDesynced) {
      toast.error('El total no corresponde a la revisión del presupuesto. Recargue los datos.', 'Concurrencia');
      return;
    }
    const writeCheck = concurrencyManager.validateWrite(selectedBudgetId);
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      toast.error(
        writeCheck.reason ||
          'No se puede quitar la partida sin una revisión válida. Recargue los datos.',
        'Concurrencia'
      );
      return;
    }
    try {
      concurrencyManager.markWritePending(true);
      setSnapshot(concurrencyManager.getSnapshot());
      await removeLineMutation.mutateAsync({
        bid: selectedBudgetId,
        lid,
        revision: snapshot.originalRevision,
      });
      await verifyPostWriteReload(selectedBudgetId);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error al quitar línea.';
      if (
        (err as { status?: number })?.status === 409 ||
        msg.includes('409') ||
        msg.includes('cambió') ||
        msg.includes('conflicto')
      ) {
        concurrencyManager.handleConflict409(undefined, msg);
        setSnapshot(concurrencyManager.getSnapshot());
        setConcurrencyConflict({
          isOpen: true,
          message: msg,
        });
        toast.error('Conflicto 409: El presupuesto fue modificado concurrentemente.', 'Concurrencia');
      } else {
        setLineError(msg);
      }
    } finally {
      concurrencyManager.markWritePending(false);
      setSnapshot(concurrencyManager.getSnapshot());
    }
  };

  const handleStartEditLine = (line: BudgetLine) => {
    if (saleLockedRef.current) return;
    if (!selectedBudgetId) return;
    if (isTotalDesynced) {
      toast.error('El total no corresponde a la revisión del presupuesto. Recargue los datos.', 'Concurrencia');
      return;
    }
    const writeCheck = concurrencyManager.validateWrite(selectedBudgetId);
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      toast.error(
        writeCheck.reason ||
          'No se puede editar la cubicación: el presupuesto no dispone de una revisión válida o se encuentra desincronizado.',
        'Concurrencia'
      );
      return;
    }
    concurrencyManager.startLineEditSession(
      selectedBudgetId,
      line.id,
      line.quantity?.toString() || '1'
    );
    setEditingLineId(line.id);
    setEditingQuantity(line.quantity?.toString() || '1');
    setSnapshot(concurrencyManager.getSnapshot());
  };

  const handleCancelEditLine = () => {
    concurrencyManager.discardLineEdit();
    setEditingLineId(null);
    setEditingQuantity('');
    setSnapshot(concurrencyManager.getSnapshot());
  };

  const handleSaveEditLine = async (line: BudgetLine) => {
    if (saleLockedRef.current) return;
    if (!selectedBudgetId) return;
    if (isTotalDesynced) {
      toast.error('El total no corresponde a la revisión del presupuesto. Recargue los datos.', 'Concurrencia');
      return;
    }
    const writeCheck = concurrencyManager.validateWrite(selectedBudgetId);
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      toast.error(
        writeCheck.reason ||
          'No se puede actualizar la cubicación sin una revisión válida. Recargue los datos.',
        'Concurrencia'
      );
      return;
    }
    if (!editingQuantity || isNaN(Number(editingQuantity)) || Number(editingQuantity) <= 0) {
      toast.error('Ingrese una cubicación mayor a cero.', 'Cubicación');
      return;
    }
    setIsUpdatingLine(true);
    try {
      concurrencyManager.markWritePending(true);
      setSnapshot(concurrencyManager.getSnapshot());
      await addLineMutation.mutateAsync({
        bid: selectedBudgetId,
        iid: line.item_id,
        quantity: new Decimal(editingQuantity),
        revision: snapshot.originalRevision,
      });
      setEditingLineId(null);
      setEditingQuantity('');
      concurrencyManager.discardLineEdit();
      toast.success('Cubicación actualizada exitosamente.', 'Partida Modificada');
      await verifyPostWriteReload(selectedBudgetId);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error al actualizar cubicación.';
      if (
        (err as { status?: number })?.status === 409 ||
        msg.includes('409') ||
        msg.includes('cambió') ||
        msg.includes('conflicto')
      ) {
        concurrencyManager.handleConflict409(undefined, msg);
        setSnapshot(concurrencyManager.getSnapshot());
        setConcurrencyConflict({
          isOpen: true,
          message: msg,
        });
        toast.error('Conflicto 409: El presupuesto fue modificado concurrentemente.', 'Concurrencia');
      } else {
        toast.error(msg, 'Error');
      }
    } finally {
      concurrencyManager.markWritePending(false);
      setSnapshot(concurrencyManager.getSnapshot());
      setIsUpdatingLine(false);
    }
  };

  const handleIssueBudget = () => {
    if (saleLockedRef.current) return;
    if (!selectedBudgetId || !budgetDetail) return;
    if (!capabilities.data?.includes('quote-validity-explicit-v1')) {
      toast.error('El servidor necesita actualizarse para emitir cotizaciones con vigencia y costos verificados.', 'Emisión');
      return;
    }
    const days = Number(quoteValidityDays);
    if (!/^\d+$/.test(quoteValidityDays) || !Number.isSafeInteger(days) || days < 1 || days > 3650) {
      toast.error('Indica una vigencia entre 1 y 3650 días.', 'Vigencia');
      return;
    }
    const validFrom = budgetDetail.date;
    if (isTotalDesynced) {
      toast.error('El total no corresponde a la revisión del presupuesto. Recargue los datos.', 'Concurrencia');
      return;
    }
    const writeCheck = concurrencyManager.validateWrite(selectedBudgetId);
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      toast.error(
        writeCheck.reason ||
          'No se puede emitir el presupuesto sin una revisión válida del servidor. Recargue los datos.',
        'Error de Revisión'
      );
      return;
    }

    const snapRev = snapshot.originalRevision;

    setConfirmDialog({
      isOpen: true,
      title: 'Confirmar Emisión Oficial',
      description:
        `La cotización será válida por ${days} días desde ${validFrom}. Al emitir se conservan los importes y el documento queda inmutable.`,
      variant: 'primary',
      confirmText: 'Emitir Presupuesto',
      onConfirm: async () => {
        setConfirmDialog((prev) => ({ ...prev, isOpen: false }));
        setActionError('');
        setActionSuccess('');

        // H09: Verificar contra snapshotRef.current para evitar stale closures
        const currentValidation = concurrencyManager.validateEmission(snapRev, selectedBudgetId);
        if (saleLockedRef.current || !currentValidation.canWrite || totalRevisionRef.current !== snapRev) {
          const reason =
            currentValidation.reason ||
            'El presupuesto fue modificado concurrentemente mientras confirmaba. Operación cancelada por seguridad.';
          setActionError(reason);
          toast.error(reason, 'Concurrencia');
          return;
        }

        try {
          concurrencyManager.markWritePending(true);
          setSnapshot(concurrencyManager.getSnapshot());

          await issueMutation.mutateAsync({
            bid: selectedBudgetId,
            revision: snapRev, validFrom, days,
          });
          setActionSuccess(
            'Presupuesto emitido e inmutable. Ya puede descargar el PDF oficial o registrar el envío.'
          );
          toast.success('Presupuesto emitido e inmutable.', 'Emisión Exitosa');
          await verifyPostWriteReload(selectedBudgetId);
        } catch (err) {
          const msg = err instanceof Error ? err.message : 'Error al emitir el presupuesto.';
          if (
            (err as { status?: number })?.status === 409 ||
            msg.includes('409') ||
            msg.includes('cambió') ||
            msg.includes('conflicto')
          ) {
            concurrencyManager.handleConflict409(undefined, msg);
            setSnapshot(concurrencyManager.getSnapshot());
            setConcurrencyConflict({
              isOpen: true,
              message: msg,
            });
            toast.error('Conflicto 409: El presupuesto fue modificado concurrentemente.', 'Concurrencia');
          } else {
            setActionError(msg);
            toast.error(msg, 'Error de Emisión');
          }
        } finally {
          concurrencyManager.markWritePending(false);
          setSnapshot(concurrencyManager.getSnapshot());
        }
      },
    });
  };

  const handleDownloadPdf = async () => {
    if (!selectedBudgetId || !budgetDetail) return;
    setIsDownloadingPdf(true);
    setActionError('');
    try {
      const pdfBytes = await api.getDocumentBytes(selectedBudgetId);
      const fileName = `Presupuesto_${budgetDetail.code}.pdf`;
      const res = await exportFile(fileName, pdfBytes, 'application/pdf');
      if (res.cancelled) {
        toast.info('Descarga cancelada por el usuario.', 'Exportación');
        return;
      }
      setExportResult(res);
      setIsExportDialogOpen(true);
      toast.success(
        `Presupuesto "${fileName}" generado exitosamente con huella criptográfica.`,
        'Descarga Oficial'
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error al generar o descargar el PDF.';
      setActionError(msg);
      toast.error(msg, 'Descarga Fallida');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const handleMarkSent = () => {
    if (!selectedBudgetId) return;
    setConfirmDialog({
      isOpen: true,
      title: 'Registrar Envío al Cliente',
      description:
        '¿Registrar envío formal al cliente? Esto creará un Proyecto operativo en estado "Enviado a cliente".',
      variant: 'primary',
      confirmText: 'Registrar Envío',
      onConfirm: async () => {
        setConfirmDialog((prev) => ({ ...prev, isOpen: false }));
        setActionError('');
        setActionSuccess('');
        try {
          await markSentMutation.mutateAsync(selectedBudgetId);
          setActionSuccess(
            'Envío registrado con éxito. Se ha generado el Proyecto de control operativo.'
          );
          toast.success('Envío registrado. Proyecto de control generado.', 'Envío a Cliente');
        } catch (err) {
          const msg =
            err instanceof Error ? err.message : 'Error al registrar envío del presupuesto.';
          setActionError(msg);
          toast.error(msg, 'Error de Envío');
        }
      },
    });
  };

  const budgetList = useMemo(() => {
    return (budgets ?? []).filter((b: BudgetSummary) => {
      const matchesSearch =
        b.code.toLowerCase().includes(search.toLowerCase()) ||
        b.project.toLowerCase().includes(search.toLowerCase()) ||
        b.client.toLowerCase().includes(search.toLowerCase());
      const matchesStatus = statusFilter === 'Todos' || b.status === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [budgets, search, statusFilter]);

  // Aggregate KPI stats
  const totalIssued = useMemo(() => {
    return (budgets ?? [])
      .filter((b) => b.status === 'Emitido')
      .reduce((acc, b) => acc.plus(new Decimal(b.total?.toString() || '0')), new Decimal(0));
  }, [budgets]);

  const totalDraft = useMemo(() => {
    return (budgets ?? [])
      .filter((b) => b.status === 'En elaboración')
      .reduce((acc, b) => acc.plus(new Decimal(b.total?.toString() || '0')), new Decimal(0));
  }, [budgets]);

  // Items options for GlassSelect
  const itemOptions = useMemo(() => {
    const search = itemSearch.trim().toLocaleLowerCase('es-CL');
    return onlyActive(items ?? []).filter((i: Item) => `${i.code} ${i.name}`.toLocaleLowerCase('es-CL').includes(search)).map((i: Item) => ({
      value: String(i.id),
      label: `${i.code} · ${i.name}`,
      description: `Unidad: ${i.unit}`,
    }));
  }, [items, itemSearch]);

  // Client options for GlassSelect
  const clientOptions = useMemo(() => {
    return [
      { value: '', label: '-- Ingresar cliente manual o seleccionar --' },
      ...(clients ?? []).map((c) => ({
        value: String(c.id),
        label: `${c.code} · ${c.name}`,
        description: c.tax_id || undefined,
      })),
    ];
  }, [clients]);

  const isIssued = budgetDetail?.status === 'Emitido';

  const conflictDialog = (
    <GlassDialog
      isOpen={concurrencyConflict.isOpen}
      onClose={() => setConcurrencyConflict({ isOpen: false, message: '' })}
      onConfirm={() => void handleReloadServerData()}
      title="Conflicto de Concurrencia (HTTP 409)"
      description={concurrencyConflict.message || 'El presupuesto fue modificado por otro usuario en otra sesión. Sus cambios en el formulario se han conservado.'}
      variant="warning"
      confirmText="Recargar datos del servidor"
      cancelText="Conservar cambios locales"
    />
  );

  return (
    <div className="space-y-6">
      {/* Top Banner Actions & Summary */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-white">
            Presupuestos y Cubicaciones
          </h2>
          <p className="mt-0.5 text-xs text-gray-400">
            Elaboración, cubicación, emisión oficial y respaldo inmutable en PDF
          </p>
        </div>
        <div className="flex flex-wrap gap-2"><RefreshCatalogButton queryKey="budgets" /><ExpiringQuotes />
        <button
          onClick={handleOpenCreate}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Plus className="h-4 w-4" />
          <span>Nuevo Presupuesto</span>
        </button>
        </div>
      </div>

      {budgetError && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">
            Error al conectar con la base de datos de presupuestos.
          </span>
        </div>
      )}

      {/* KPI Stats Ribbon */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <GlassCard className="p-4">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-gray-400">
                Monto Emitido Oficial
              </p>
              <p className="mt-1 text-xl font-bold tabular-nums text-[var(--cx-ink)]">
                {formatMoney(totalIssued)}
              </p>
              <p className="mt-0.5 text-[11px] text-emerald-400">
                {(budgets ?? []).filter((b) => b.status === 'Emitido').length} presupuestos emitidos
              </p>
            </div>
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/15 p-2.5 text-emerald-400">
              <ShieldCheck className="h-5 w-5" />
            </div>
          </div>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-gray-400">
                Propuestas en Elaboración
              </p>
              <p className="mt-1 text-xl font-bold tabular-nums text-[var(--cx-ink)]">
                {formatMoney(totalDraft)}
              </p>
              <p className="mt-0.5 text-[11px] text-amber-400">
                {(budgets ?? []).filter((b) => b.status === 'En elaboración').length} en borrador
              </p>
            </div>
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/15 p-2.5 text-amber-400">
              <FileText className="h-5 w-5" />
            </div>
          </div>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-gray-400">
                Total Cartera Cotizada
              </p>
              <p className="mt-1 text-xl font-bold tabular-nums text-[var(--cx-ink)]">
                {formatMoney(totalIssued.plus(totalDraft))}
              </p>
              <p className="mt-0.5 text-[11px] text-gray-400">
                {(budgets ?? []).length} ofertas totales
              </p>
            </div>
            <div className="rounded-xl border border-red-500/20 bg-red-600/15 p-2.5 text-red-400">
              <DollarSign className="h-5 w-5" />
            </div>
          </div>
        </GlassCard>
      </div>

      {/* Filter and Search Bar */}
      <GlassCard className="p-4">
        <div className="flex flex-col gap-4 sm:flex-row">
          <div className="flex-1">
            <SearchInput
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onClear={() => setSearch('')}
              placeholder="Buscar por código, proyecto, cliente..."
            />
          </div>
          <div className="w-full sm:w-56">
            <GlassSelect
              options={statusOptions}
              value={statusFilter}
              onValueChange={setStatusFilter}
            />
          </div>
        </div>
      </GlassCard>

      {/* Budgets Table */}
      <GlassCard className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
              <tr>
                <th className="px-4 py-3">Código</th>
                <th className="px-4 py-3">Fecha</th>
                <th className="px-4 py-3">Proyecto</th>
                <th className="px-4 py-3">Cliente</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3 text-right">Total CLP</th>
                <th className="px-4 py-3 text-center">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--cx-line)] text-xs">
              {loadingBudgets ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-[var(--cx-muted)]">
                    Cargando presupuestos...
                  </td>
                </tr>
              ) : budgetList.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-[var(--cx-muted)]">
                    No se encontraron presupuestos registrados.
                  </td>
                </tr>
              ) : (
                budgetList.map((b) => (
                  <tr key={b.id || b.code} className="transition-colors hover:bg-[var(--cx-raised)]">
                    <td className="px-4 py-3 font-mono font-bold text-red-800 dark:text-red-400">{b.code}</td>
                    <td className="px-4 py-3 font-mono text-[var(--cx-muted)]">{b.date}</td>
                    <td className="px-4 py-3 font-semibold text-[var(--cx-ink)]">{b.project}</td>
                    <td className="px-4 py-3 text-[var(--cx-muted)]">{b.client}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                          b.status === 'Emitido'
                            ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-800 dark:text-emerald-400'
                            : 'border border-amber-500/30 bg-amber-500/20 text-amber-800 dark:text-amber-400'
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-right font-bold tabular-nums text-[var(--cx-ink)]">
                      {formatMoney(b.total)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={() => {
                          handleSelectBudget(b.id);
                        }}
                        className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-1 text-xs font-medium text-[var(--cx-ink)] transition-colors hover:border-current"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        <span>Abrir</span>
                      </button>
                      {b.status === 'En elaboración' && <DeleteDraftBudgetButton id={b.id} code={b.code} />}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>

      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => { if (!isSubmittingBudget) handleCloseCreateModal(); }}
        title={editingBudgetId ? 'Editar Borrador de Presupuesto' : 'Nuevo Presupuesto'}
        size="lg"
        closeOnOverlayClick={false}
        closeOnEscape={!isSubmittingBudget && !concurrencyConflict.isOpen}
        showCloseButton={!isSubmittingBudget}
      >
        {createError && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            <AlertCircle className="h-4 w-4 flex-shrink-0" />
            <span>{createError}</span>
          </div>
        )}

        {uncertainCreate && !editingBudgetId && (
          <div className="mb-4 space-y-2 text-sm" role="status">
            <p>Puedes cerrar esta ventana. Antes de volver a crear un presupuesto, revisa si el envío anterior se guardó.</p>
            <button type="button" disabled={isSubmittingBudget} className="rounded-lg border border-[var(--cx-line)] px-3 py-2" onClick={() => {
              setIsSubmittingBudget(true);
              void api.getBudgetSummaries().then((rows) => {
                setCreateCandidates(rows.filter((row) => !createBaseline.includes(row.id)));
                void queryClient.invalidateQueries({ queryKey: ['budgets'] });
              }).catch(() => setCreateError('No se pudo consultar la lista. No vuelva a enviar hasta comprobarla.')).finally(() => setIsSubmittingBudget(false));
            }}>Consultar presupuestos nuevos</button>
            {createCandidates && <>
              <p>Compruebe cuáles registros corresponden a su operación:</p>
              <ul>{createCandidates.map((row) => <li key={row.id}>{row.code} · {row.project} · {row.date}</li>)}</ul>
              {createCandidates.length === 0 && <p>No aparecen presupuestos nuevos en la consulta.</p>}
              <button type="button" className="rounded-lg border border-[var(--cx-line)] px-3 py-2" onClick={() => {
                try {
                  if (!createMarkerKey) throw new Error();
                  localStorage.removeItem(createMarkerKey);
                  if (localStorage.getItem(createMarkerKey) !== null) throw new Error();
                  setUncertainCreate(false);
                  handleCloseCreateModal();
                } catch { setCreateError('No se pudo registrar la revisión. No vuelva a intentar todavía.'); }
              }}>Ya revisé la lista</button>
            </>}
          </div>
        )}

        {createSuccess && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
            <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
            <span>{createSuccess}</span>
          </div>
        )}

        <form
          onSubmit={(e) => {
            void handleCreateBudget(e);
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label
                  htmlFor="budget-code"
                  className="block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                >
                  Código
                </label>
                <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-400">
                  {editingBudgetId ? 'Asignado' : 'Automático'}
                </span>
              </div>
              <input
                id="budget-code"
                type="text"
                value={
                  editingBudgetId
                    ? createFormData.code
                    : 'El código se generará automáticamente al guardar'
                }
                readOnly
                disabled
                className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 font-mono text-sm text-[var(--cx-muted)] focus:outline-none cursor-not-allowed opacity-80"
              />
            </div>
            <div>
              <label
                htmlFor="budget-date"
                className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
              >
                Fecha *
              </label>
              <input
                id="budget-date"
                type="date"
                value={createFormData.date}
                onChange={(e) => updateFormField('date', e.target.value)}
                className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                required
              />
            </div>
          </div>

          {!editingBudgetId && <div>
            <label htmlFor="existing-project" className="mb-1 block text-xs font-semibold text-[var(--cx-muted)]">Proyecto existente (opcional)</label>
            <select id="existing-project" value={targetProjectId} onChange={(event) => {
              const value = event.target.value;
              setTargetProjectId(value);
              const selected = projects?.find((project) => String(project.id) === value);
              if (selected) updateFormField('project', selected.project);
            }} className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)]">
              <option value="">Obra nueva</option>
              {(projects ?? []).filter((project) => project.state !== 'Proyecto Finalizado').map((project) => <option key={project.id} value={project.id}>{project.project_code} · {project.project}</option>)}
            </select>
            <p className="mt-1 text-xs text-[var(--cx-muted)]">Si el proyecto aún no tiene presupuesto, será su presupuesto base; de lo contrario se vinculará como adicional sin cambiar sus costos.</p>
          </div>}
          <div>
            <label
              htmlFor="budget-project"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Nombre del Proyecto u Obra *
            </label>
            <input
              id="budget-project"
              type="text"
              value={createFormData.project}
              onChange={(e) => updateFormField('project', e.target.value)}
              placeholder="ej. Construcción Galpón Industrial Lote 4"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
            <p className="mt-1 text-xs text-[var(--cx-muted)]">Para una obra nueva, el proyecto de control se crea al emitir el presupuesto y registrar su envío.</p>
          </div>

          <div>
            <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
              Cliente o Razón Social (opcional en borrador)
            </span>
            {clients && clients.length > 0 && (
              <div className="mb-2">
                <GlassSelect
                  options={clientOptions}
                  value={createFormData.clientId}
                  onValueChange={handleClientSelectChange}
                  placeholder="Seleccionar cliente guardado..."
                />
              </div>
            )}
            <input
              id="budget-client"
              type="text"
              value={createFormData.client}
              onChange={(e) => updateFormField('client', e.target.value)}
              placeholder="O ingrese nombre de cliente manualmente..."
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[var(--cx-line)] pt-4">
            <button
              type="button"
              onClick={handleCloseCreateModal}
              className="rounded-lg border border-[var(--cx-line)] bg-white/5 px-4 py-2 text-xs font-medium text-[var(--cx-muted)] hover:bg-white/10 hover:text-[var(--cx-ink)]"
              disabled={isSubmittingBudget}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
              disabled={isSubmittingBudget || uncertainCreate || (!!editingBudgetId && isWriteBlocked)}
            >
              {isSubmittingBudget
                ? 'Guardando...'
                : editingBudgetId
                  ? 'Guardar Cambios'
                  : 'Crear Presupuesto'}
            </button>
          </div>
        </form>
        {conflictDialog}
      </Modal>

      {/* Modal Detalle Completo de Presupuesto (Líneas, Emisión, PDF, Envío) */}
      {selectedBudgetId && budgetDetail && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card flex max-h-[calc(100dvh-2rem)] w-full max-w-4xl flex-col overflow-y-auto overscroll-contain rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-4 shadow-2xl sm:p-6">
            {/* Header */}
            <div className="flex flex-shrink-0 flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded-md border border-red-500/30 bg-red-600/20 px-2.5 py-0.5 font-mono text-xs font-bold text-red-400">
                    {budgetDetail.code}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                      isIssued
                        ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                        : 'border border-amber-500/30 bg-amber-500/20 text-amber-400'
                    }`}
                  >
                    {budgetDetail.status}
                  </span>
                  <h3 className="text-base font-bold text-white">{budgetDetail.project}</h3>
                </div>
                <p className="mt-1 text-xs text-gray-400">
                  Cliente:{' '}
                  <span className="font-semibold text-gray-200">{budgetDetail.client}</span> ·
                  Fecha: <span className="font-mono">{budgetDetail.date}</span>
                </p>
              </div>

              <button
                type="button"
                aria-label="Cerrar detalle de presupuesto"
                onClick={() => handleSelectBudget(null)}
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {linkedProject.data && <Link to="/projects" state={{ search: linkedProject.data.project_code }} className="mt-3 inline-block text-sm font-semibold text-red-600 underline focus-visible:outline focus-visible:outline-2">Ver proyecto {linkedProject.data.project_code}</Link>}
            {/* Notification messages */}
            {isIssued && <div role="status" className="mt-3 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-3 text-sm text-[var(--cx-ink)]">Este presupuesto está emitido y conserva sus valores históricos. Para realizar cambios, crea una revisión o duplica el presupuesto.</div>}
            {isRevisionDesynced && (
              <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-amber-200">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 flex-shrink-0 text-amber-400" />
                  <span className="text-xs">
                    Desincronización de revisión detectada entre cabecera y partidas. Escrituras bloqueadas por seguridad. Recargue los datos.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleReloadServerData()}
                  className="rounded-lg border border-amber-500/30 bg-amber-500/20 px-2.5 py-1 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/30"
                >
                  Recargar
                </button>
              </div>
            )}
            {isTotalDesynced && <div role="alert" className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">El total no corresponde a la revisión del presupuesto. Recargue los datos antes de guardar.</div>}
            {isMissingRevision && (
              <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-amber-200">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 flex-shrink-0 text-amber-400" />
                  <span className="text-xs">
                    Falta la cabecera de revisión de concurrencia X-SEFEL-Budget-Revision del servidor. Escrituras bloqueadas por seguridad.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleReloadServerData()}
                  className="rounded-lg border border-amber-500/30 bg-amber-500/20 px-2.5 py-1 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/30"
                >
                  Recargar
                </button>
              </div>
            )}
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

            {/* Total Display & Actions Bar */}
            <div className="mt-4 flex flex-shrink-0 flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-raised)] p-4">
              <div>
                <span className="block text-[10px] font-semibold uppercase tracking-wider text-gray-400">
                  Suma de precios registrados
                </span>
                <p className="font-mono text-2xl font-bold tabular-nums text-[var(--cx-ink)]">
                  {formatMoney(totalAmount)}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <DuplicateBudgetDialog sourceId={selectedBudgetId} sourceCode={budgetDetail.code} onCreated={handleSelectBudget} />
                <BudgetRevisionHistory key={`history-${selectedBudgetId}`} budgetId={selectedBudgetId} onSelect={handleSelectBudget} />
                {isIssued && <QuoteValidityDialog key={`validity-${selectedBudgetId}`} budgetId={selectedBudgetId} />}
                {isIssued && <DuplicateBudgetDialog key={`revision-${selectedBudgetId}`} mode="revision" sourceId={selectedBudgetId} sourceCode={budgetDetail.code} onCreated={handleSelectBudget} />}
                {!isIssued ? (
                  <>
                    <label className="text-xs">Vigencia en días
                      <input aria-label="Vigencia en días" type="number" min="1" max="3650" step="1" value={quoteValidityDays}
                        onChange={event => setQuoteValidityDays(event.target.value)} disabled={isWriteBlocked}
                        className="ml-2 w-20 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" />
                    </label>
                    <button
                      onClick={handleOpenEditBudget}
                      disabled={isWriteBlocked}
                      className="flex items-center gap-1.5 rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-1.5 text-xs font-medium text-[var(--cx-ink)] transition-colors hover:bg-[var(--cx-glow)] disabled:opacity-50"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      <span>Editar Borrador</span>
                    </button>
                    <button
                      onClick={() => {
                        void handleIssueBudget();
                      }}
                      disabled={isWriteBlocked || issueMutation.isPending || !lines || lines.length === 0}
                      className="flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-1.5 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                      title="Emitir oficialmente el presupuesto (congela precios)"
                    >
                      <FileCheck2 className="h-4 w-4" />
                      <span>{issueMutation.isPending ? 'Emitiendo...' : 'Emitir Presupuesto'}</span>
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => setPreviewBudgetId(selectedBudgetId)}
                      className="flex items-center gap-1.5 rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3.5 py-1.5 text-xs font-semibold text-[var(--cx-ink)] hover:bg-[var(--cx-glow)]"
                    >
                      <Eye className="h-4 w-4" />
                      <span>Ver PDF</span>
                    </button>
                    <button
                      onClick={() => {
                        void handleDownloadPdf();
                      }}
                      disabled={isDownloadingPdf}
                      className="flex items-center gap-1.5 rounded-lg border border-blue-500/30 bg-blue-600/80 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-600 disabled:opacity-50"
                      title="Descargar documento PDF oficial con hash criptográfico"
                    >
                      <Download className="h-4 w-4" />
                      <span>{isDownloadingPdf ? 'Generando PDF...' : 'Descargar PDF Oficial'}</span>
                    </button>
                    <button
                      onClick={() => {
                        void handleMarkSent();
                      }}
                      disabled={markSentMutation.isPending}
                      className="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                      title="Registrar envío al cliente y crear Proyecto de control"
                    >
                      <Send className="h-4 w-4" />
                      <span>
                        {markSentMutation.isPending
                          ? 'Registrando...'
                          : 'Registrar Envío (Crear Proyecto)'}
                      </span>
                    </button>
                  </>
                )}
              </div>
            </div>

            {selectedBudgetId && user && <BudgetSalePricing key={selectedBudgetId} budgetId={selectedBudgetId} revision={snapshot?.originalRevision ?? null} readOnly={isIssued} blocked={isBudgetWriteBlocked} account={user.name} reload={(expectedRevision) => verifyPostWriteReload(selectedBudgetId, expectedRevision)} onLockChange={handleSaleLockChange} />}

            {/* Form Add Line with GlassSelect (Only if not issued) */}
            {!isIssued && (
              <form
                onSubmit={(e) => {
                  void handleAddLine(e);
                }}
                className="mt-4 flex flex-shrink-0 flex-wrap items-end gap-3 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-raised)] p-4"
              >
                <div className="min-w-[240px] flex-1">
                  <label htmlFor="budget-item-search" className="mb-1 block text-xs font-semibold text-[var(--cx-muted)]">Buscar partida por nombre o código</label>
                  <input id="budget-item-search" value={itemSearch} onChange={(event) => { setItemSearch(event.target.value); setSelectedItemId(''); }} placeholder="Escribe el nombre o código..." className="mb-2 w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)]" />
                  <GlassSelect
                    label="Agregar Partida Constructiva al Presupuesto"
                    options={itemOptions}
                    value={selectedItemId}
                    onValueChange={setSelectedItemId}
                    placeholder="Seleccionar partida del catálogo..."
                  />
                  {itemSearch.trim() && itemOptions.length === 0 && <p className="mt-1 text-xs text-[var(--cx-muted)]">No se encontraron partidas activas.</p>}
                </div>
                <div className="w-28">
                  <label
                    htmlFor="budget-line-quantity"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                  >
                    Cubicación
                  </label>
                  <input
                    id="budget-line-quantity"
                    type="number"
                    step="0.0001"
                    min="0.0001"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>
                <button
                  type="submit"
                  disabled={isWriteBlocked || addLineMutation.isPending || !selectedItemId}
                  className="flex items-center gap-1 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                >
                  <Plus className="h-4 w-4" />
                  <span>{addLineMutation.isPending ? 'Agregando...' : 'Cubicar'}</span>
                </button>
              </form>
            )}

            {lineError && (
              <div className="mt-2 flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-2 text-xs text-red-300">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>{lineError}</span>
              </div>
            )}

            {/* Lines Table */}
            <div className="mt-4 flex flex-none flex-col overflow-hidden rounded-xl border border-[var(--cx-line)]">
              <div className="overflow-x-auto">
                <table className="w-full text-left">
                  <thead className="sticky top-0 border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                    <tr>
                      <th className="px-3 py-2.5">Código</th>
                      <th className="px-3 py-2.5">Partida</th>
                      <th className="px-3 py-2.5">Unidad</th>
                      <th className="px-3 py-2.5 text-right">Cubicación</th>
                      <th className="px-3 py-2.5 text-right">Precio Unit. CLP</th>
                      <th className="px-3 py-2.5 text-right">Subtotal CLP</th>
                      {!isIssued && <th className="px-3 py-2.5 text-center">Acción</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--cx-line)] text-xs">
                    {loadingLines ? (
                      <tr>
                        <td colSpan={isIssued ? 6 : 7} className="px-3 py-10 text-center text-[var(--cx-muted)]">
                          Cargando partidas del presupuesto...
                        </td>
                      </tr>
                    ) : !lines || lines.length === 0 ? (
                      <tr>
                        <td colSpan={isIssued ? 6 : 7} className="px-3 py-10 text-center text-[var(--cx-muted)]">
                          No hay partidas cubicadas en este presupuesto. Agregue una partida arriba.
                        </td>
                      </tr>
                    ) : (
                      lines.map((line: BudgetLine) => (
                        <tr key={line.id} className="transition-colors hover:bg-[var(--cx-raised)]">
                          <td className="px-3 py-2.5 font-mono font-semibold text-red-800 dark:text-red-400">
                            {line.code}
                          </td>
                          <td className="px-3 py-2.5 font-medium text-[var(--cx-ink)]">{line.name}</td>
                          <td className="px-3 py-2.5 text-[var(--cx-muted)]">{line.unit}</td>
                          <td className="px-3 py-2.5 whitespace-nowrap text-right tabular-nums text-[var(--cx-ink)]">
                            {!isIssued && editingLineId === line.id ? (
                              <div className="flex items-center justify-end gap-1">
                                <input
                                  type="number"
                                  step="0.0001"
                                  min="0.0001"
                                  value={editingQuantity}
                                  onChange={(e) => setEditingQuantity(e.target.value)}
                                  className="w-20 rounded border border-red-500/50 bg-[var(--cx-raised)] px-1.5 py-0.5 text-right text-xs tabular-nums text-[var(--cx-ink)] focus-visible:outline-2 focus-visible:outline-red-500"
                                  onKeyDown={(e) => {
                                    if (e.key === 'Enter') void handleSaveEditLine(line);
                                    if (e.key === 'Escape') handleCancelEditLine();
                                  }}
                                />
                                <button
                                  onClick={() => {
                                    void handleSaveEditLine(line);
                                  }}
                                  disabled={isWriteBlocked || isUpdatingLine}
                                  className="rounded p-1 text-emerald-800 dark:text-emerald-400 hover:bg-emerald-500/20 disabled:opacity-50"
                                  title="Guardar cubicación"
                                >
                                  <Check className="h-3.5 w-3.5" />
                                </button>
                                <button
                                  onClick={handleCancelEditLine}
                                  className="rounded p-1 text-[var(--cx-muted)] hover:bg-white/10"
                                  title="Cancelar"
                                >
                                  <X className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            ) : (
                              <span>{formatCubication(line.quantity)}</span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 whitespace-nowrap text-right tabular-nums text-[var(--cx-ink)]">
                            {formatUnitCost(line.unit_price)}
                          </td>
                          <td className="px-3 py-2.5 whitespace-nowrap text-right font-bold tabular-nums text-[var(--cx-ink)]">
                            {formatMoney(line.subtotal)}
                          </td>
                          {!isIssued && (
                            <td className="px-3 py-2.5 text-center">
                              <div className="flex items-center justify-center gap-1">
                                {editingLineId !== line.id && (
                                  <button
                                    onClick={() => handleStartEditLine(line)}
                                    disabled={isWriteBlocked}
                                    className="rounded-md p-1 text-[var(--cx-muted)] transition-colors hover:bg-[var(--cx-raised)] hover:text-[var(--cx-ink)] disabled:opacity-50"
                                    title="Modificar cubicación"
                                  >
                                    <Edit2 className="h-3.5 w-3.5" />
                                  </button>
                                )}
                                <button
                                  onClick={() => {
                                    void handleRemoveLine(line.id);
                                  }}
                                  disabled={isWriteBlocked || removeLineMutation.isPending}
                                  className="rounded-md p-1 text-[var(--cx-muted)] transition-colors hover:bg-[var(--cx-raised)] hover:text-red-800 dark:hover:text-red-400 disabled:opacity-50"
                                  title="Eliminar línea"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            </td>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="mt-4 flex flex-shrink-0 justify-end border-t border-white/10 pt-4">
              <button
                type="button"
                onClick={() => handleSelectBudget(null)}
                className="rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-4 py-2 text-xs font-medium text-[var(--cx-ink)] hover:bg-[var(--cx-glow)]"
              >
                Cerrar
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation GlassDialog */}
      <GlassDialog
        isOpen={confirmDialog.isOpen}
        onClose={() => setConfirmDialog((p) => ({ ...p, isOpen: false }))}
        onConfirm={confirmDialog.onConfirm}
        title={confirmDialog.title}
        description={confirmDialog.description}
        variant={confirmDialog.variant}
        confirmText={confirmDialog.confirmText}
      />

      {!isCreateModalOpen && conflictDialog}

      {previewBudgetId !== null && <BudgetPdfPreview budgetId={previewBudgetId} onClose={() => setPreviewBudgetId(null)} />}

      {/* Export Confirmation Dialog with SHA-256 */}
      <ExportConfirmationDialog
        isOpen={isExportDialogOpen}
        onClose={() => setIsExportDialogOpen(false)}
        result={exportResult}
        title="Presupuesto Oficial Exportado"
      />
    </div>
  );
}
