import { SystemMetricsPanel } from './SystemMetricsPanel';
import { useQuery } from '@tanstack/react-query';
import { hasInstallationOwner } from '../services/api';
import { WorkersPanel } from './WorkersPanel';
import { SessionsPanel } from './SessionsPanel';
import {
  Plus,
  Lock,
  Unlock,
  AlertCircle,
  CheckCircle2,
  History,
  ShieldAlert,
  UserCheck,
  Filter,
} from 'lucide-react';
import { useState, useMemo } from 'react';
import {
  useAccounts,
  useCreateAccount,
  useBlockAccount,
  useUnblockAccount,
  useSecurityEvents,
  useIpBlocks,
  useBlockIp,
  useUnblockIp,
} from '../hooks/useQueries';
import type { Account, SecurityEvent, IpBlock, UserRole } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard, GlassCardContent } from '../components/ui/GlassCard';
import { GlassDialog } from '../components/ui/GlassDialog';
import { Modal } from '../components/ui/Modal';
import { useToast } from '../hooks/useToast';
import { formatRut, validateRut } from '../utils/rut';

const roleOptions = [
  {
    value: 'Jefe de Terreno',
    label: 'Jefe de Terreno',
    description: 'Acceso a catálogo, cubicación y proyectos',
  },
  {
    value: 'Cargo Mayor',
    label: 'Cargo Mayor',
    description: 'Emisión de presupuestos y gestión financiera',
  },
  {
    value: 'Administrador',
    label: 'Administrador',
    description: 'Seguridad y cuentas; acceso comercial reservado a otros perfiles',
  },
];

export function AdminPage() {
  const installation = useQuery({
    queryKey: ['installation-owner'],
    queryFn: hasInstallationOwner,
    retry: false,
  });
  const [activeTab, setActiveTab] = useState<'workers' | 'users' | 'events' | 'ips' | 'metrics' | 'sessions'>('workers');
  const [search, setSearch] = useState('');
  const [eventCategoryFilter, setEventCategoryFilter] = useState('all');
  const [currentTimestamp] = useState(() => Math.floor(Date.now() / 1000));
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

  // Queries
  const { data: accounts, isLoading: loadingAccounts, error: accountError } = useAccounts();
  const { data: events, isLoading: loadingEvents, error: eventsError } = useSecurityEvents();
  const { data: ipBlocks, isLoading: loadingIps, error: ipError } = useIpBlocks();

  // Mutations
  const createAccountMutation = useCreateAccount();
  const blockAccountMutation = useBlockAccount();
  const unblockAccountMutation = useUnblockAccount();
  const blockIpMutation = useBlockIp();
  const unblockIpMutation = useUnblockIp();

  // Modal Crear Cuenta / Trabajador
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newUser, setNewUser] = useState({
    name: '',
    rut: '',
    title: '',
    password: '',
    role: 'Jefe de Terreno' as UserRole,
  });
  const [formError, setFormError] = useState('');
  const [formSuccess, setFormSuccess] = useState('');

  // Modal Bloquear IP
  const [isIpModalOpen, setIsIpModalOpen] = useState(false);
  const [newIp, setNewIp] = useState('');
  const [ipFormError, setIpFormError] = useState('');

  const [actionError, setActionError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  const handleOpenCreate = () => {
    setNewUser({
      name: '',
      rut: '',
      title: '',
      password: '',
      role: 'Jefe de Terreno',
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    setFormSuccess('');

    const cleanName = newUser.name.trim().toLowerCase();
    if (!cleanName || cleanName.length < 3 || cleanName.length > 60) {
      setFormError('El usuario debe tener entre 3 y 60 caracteres.');
      return;
    }
    if (!/^[a-z0-9][a-z0-9._-]{2,59}$/.test(cleanName)) {
      setFormError(
        'Usuario inválido: debe iniciar con letra o número y contener solo letras minúsculas, números, punto o guiones.'
      );
      return;
    }

    if (newUser.rut.trim() && !validateRut(newUser.rut.trim())) {
      setFormError(
        'El RUT chileno ingresado no es válido (compruebe dígito verificador módulo 11).'
      );
      return;
    }

    if (!newUser.password || newUser.password.length < 12 || newUser.password.length > 128) {
      setFormError('La contraseña debe tener entre 12 y 128 caracteres.');
      return;
    }

    try {
      await createAccountMutation.mutateAsync({
        name: cleanName,
        password: newUser.password,
        role: newUser.role,
      });
      setFormSuccess('Cuenta de trabajador creada exitosamente.');
      setTimeout(() => {
        setIsModalOpen(false);
      }, 700);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error al crear cuenta.');
    }
  };

  const handleToggleLock = async (acc: Account) => {
    const isLocked = acc.locked_until > currentTimestamp;
    setActionError('');
    setActionSuccess('');

    if (isLocked) {
      try {
        await unblockAccountMutation.mutateAsync(acc.name);
        setActionSuccess(`Cuenta "${acc.name}" desbloqueada exitosamente.`);
        toast.success(`Cuenta "${acc.name}" desbloqueada.`, 'Seguridad');
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Error al modificar estado de la cuenta.';
        setActionError(msg);
        toast.error(msg, 'Error');
      }
    } else {
      setConfirmDialog({
        isOpen: true,
        title: 'Bloquear Cuenta de Usuario',
        description: `¿Confirma el bloqueo temporal de la cuenta "${acc.name}" por 8 horas? El usuario no podrá iniciar sesión durante este periodo.`,
        variant: 'danger',
        confirmText: 'Bloquear 8 Horas',
        onConfirm: async () => {
          setConfirmDialog((p) => ({ ...p, isOpen: false }));
          try {
            await blockAccountMutation.mutateAsync(acc.name);
            setActionSuccess(`Cuenta "${acc.name}" bloqueada temporalmente.`);
            toast.warning(`Cuenta "${acc.name}" bloqueada por 8 horas.`, 'Bloqueo Temporal');
          } catch (err) {
            const msg =
              err instanceof Error ? err.message : 'Error al modificar estado de la cuenta.';
            setActionError(msg);
            toast.error(msg, 'Error');
          }
        },
      });
    }
  };

  const handleBlockIp = async (e: React.FormEvent) => {
    e.preventDefault();
    setIpFormError('');
    if (!newIp.trim()) return;

    try {
      await blockIpMutation.mutateAsync(newIp.trim());
      setIsIpModalOpen(false);
      setNewIp('');
      setActionSuccess(`IP ${newIp.trim()} bloqueada por 8 horas.`);
    } catch (err) {
      setIpFormError(err instanceof Error ? err.message : 'Error al bloquear IP.');
    }
  };

  const handleUnblockIp = async (ip: string) => {
    setActionError('');
    try {
      await unblockIpMutation.mutateAsync(ip);
      setActionSuccess(`IP ${ip} desbloqueada.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Error al desbloquear IP.');
    }
  };

  const filteredUsers = useMemo(() => {
    return (accounts ?? []).filter((u: Account) => {
      const term = search.toLowerCase();
      return u.name.toLowerCase().includes(term) || u.role.toLowerCase().includes(term);
    });
  }, [accounts, search]);

  const filteredEvents = useMemo(() => {
    return (events ?? []).filter((e: SecurityEvent) => {
      if (eventCategoryFilter !== 'all') {
        const ev = (e.event || '').toLowerCase();
        if (eventCategoryFilter === 'login' && !ev.includes('login') && !ev.includes('auth'))
          return false;
        if (eventCategoryFilter === 'lock' && !ev.includes('block') && !ev.includes('lock'))
          return false;
        if (eventCategoryFilter === 'admin' && !ev.includes('account') && !ev.includes('user'))
          return false;
      }
      if (!search.trim()) return true;
      const term = search.toLowerCase();
      return (
        (e.account || '').toLowerCase().includes(term) ||
        (e.event || '').toLowerCase().includes(term) ||
        (e.origin || '').toLowerCase().includes(term) ||
        (e.detail || '').toLowerCase().includes(term)
      );
    });
  }, [events, search, eventCategoryFilter]);

  return (
    <div className="min-w-0 space-y-4">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-[var(--cx-ink)]">
            Administración y seguridad
          </h2>
          <p className="mt-0.5 text-sm text-[var(--cx-muted)]">
            Gestión de trabajadores, roles de acceso, bitácora de auditoría y protección de red
          </p>
        </div>
      </div>

      {(accountError || eventsError || ipError) && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">
            Error al conectar con los servicios de administración y seguridad.
          </span>
        </div>
      )}

      {actionError && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
          <AlertCircle className="h-4 w-4 flex-shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {actionSuccess && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      <GlassCard>
        {/* Navigation Tabs */}
        <div className="border-b border-[var(--cx-line)] px-4 sm:px-6">
          <nav className="flex flex-wrap gap-x-5" aria-label="Pestañas de administración">
            <button
              type="button"
              aria-pressed={activeTab === 'workers'}
              onClick={() => setActiveTab('workers')}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'workers'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <span>Solicitudes y trabajadores</span>
            </button>
            <button
              type="button"
              aria-pressed={activeTab === 'users'}
              onClick={() => {
                setActiveTab('users');
                setSearch('');
              }}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'users'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <UserCheck className="h-4 w-4" />
              <span>Cuentas y bloqueos ({accounts?.length ?? 0})</span>
            </button>
            <button
              type="button"
              aria-pressed={activeTab === 'events'}
              onClick={() => {
                setActiveTab('events');
                setSearch('');
              }}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'events'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <History className="h-4 w-4" />
              <span>Bitácora de auditoría ({events?.length ?? 0})</span>
            </button>
            <button
              type="button"
              aria-pressed={activeTab === 'ips'}
              onClick={() => {
                setActiveTab('ips');
                setSearch('');
              }}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'ips'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <ShieldAlert className="h-4 w-4" />
              <span>Protección de red ({ipBlocks?.length ?? 0})</span>
            </button>
            <button
              type="button"
              aria-pressed={activeTab === 'sessions'}
              onClick={() => setActiveTab('sessions')}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'sessions'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              Sesiones
            </button>
            <button
              type="button"
              aria-pressed={activeTab === 'metrics'}
              onClick={() => setActiveTab('metrics')}
              className={`flex items-center gap-2 border-b-2 py-4 text-xs font-semibold transition-colors ${
                activeTab === 'metrics'
                  ? 'border-red-600 text-red-700 dark:text-red-400'
                  : 'border-transparent text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              Monitoreo
            </button>
          </nav>
        </div>

        {activeTab === 'workers' && <WorkersPanel />}
        {activeTab === 'sessions' && <SessionsPanel />}
        {activeTab === 'metrics' && <SystemMetricsPanel />}

        {/* Tab 1: Cuentas */}
        {activeTab === 'users' && (
          <GlassCardContent className="space-y-4">
            <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
              <div className="w-full sm:max-w-md">
                <SearchInput
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onClear={() => setSearch('')}
                  placeholder="Buscar por usuario o perfil..."
                />
              </div>
              {installation.data === false && (
                <button
                  onClick={handleOpenCreate}
                  className="flex w-full items-center justify-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 sm:w-auto"
                >
                  <Plus className="h-4 w-4" />
                  <span>Registrar Trabajador</span>
                </button>
              )}
            </div>

            <div className="overflow-x-auto rounded-xl border border-[var(--cx-line)]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                  <tr>
                    <th className="px-4 py-3">Usuario</th>
                    <th className="px-4 py-3">Perfil</th>
                    <th className="px-4 py-3 text-center">Intentos Fallidos</th>
                    <th className="px-4 py-3">Estado de Cuenta</th>
                    <th className="px-4 py-3 text-center">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--cx-line)]">
                  {loadingAccounts ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        Cargando cuentas...
                      </td>
                    </tr>
                  ) : filteredUsers.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        No se encontraron cuentas registradas.
                      </td>
                    </tr>
                  ) : (
                    filteredUsers.map((u: Account) => {
                      const isLocked = u.locked_until > currentTimestamp;
                      return (
                        <tr key={u.name} className="transition-colors hover:bg-[var(--cx-raised)]">
                          <td className="px-4 py-3 font-mono font-medium text-[var(--cx-ink)]">{u.name}</td>
                          <td className="px-4 py-3">
                            <span
                              className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                                u.role === 'Administrador'
                                  ? 'border border-purple-500/30 bg-purple-500/20 text-purple-800 dark:text-purple-400'
                                  : u.role === 'Cargo Mayor'
                                    ? 'border border-blue-500/30 bg-blue-500/20 text-blue-800 dark:text-blue-400'
                                    : 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-800 dark:text-emerald-400'
                              }`}
                            >
                              {u.role}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-center font-mono text-[var(--cx-muted)]">
                            {u.failures}
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                                isLocked
                                  ? 'border border-red-500/30 bg-red-500/20 text-red-800 dark:text-red-400'
                                  : 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-800 dark:text-emerald-400'
                              }`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${isLocked ? 'bg-red-400' : 'bg-emerald-400'}`}
                              />
                              {isLocked ? 'Bloqueada' : 'Activa'}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-center">
                            <button
                              onClick={() => {
                                void handleToggleLock(u);
                              }}
                              disabled={
                                blockAccountMutation.isPending || unblockAccountMutation.isPending
                              }
                              className={`inline-flex items-center gap-1 whitespace-nowrap rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                                isLocked
                                  ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-800 hover:bg-emerald-500/20 dark:text-emerald-300'
                                  : 'border-amber-500/20 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20'
                              }`}
                              title={isLocked ? 'Desbloquear cuenta' : 'Bloquear cuenta'}
                            >
                              {isLocked ? (
                                <Unlock className="h-3.5 w-3.5" />
                              ) : (
                                <Lock className="h-3.5 w-3.5" />
                              )}
                              <span>{isLocked ? 'Desbloquear' : 'Bloquear'}</span>
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </GlassCardContent>
        )}

        {/* Tab 2: Auditoría */}
        {activeTab === 'events' && (
          <GlassCardContent className="space-y-4">
            <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
              <div className="w-full sm:max-w-md">
                <SearchInput
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onClear={() => setSearch('')}
                  placeholder="Filtrar por usuario, acción o IP..."
                />
              </div>

              <div className="flex items-center gap-1.5 text-xs">
                <Filter className="mr-1 h-3.5 w-3.5 text-gray-400" />
                <button
                  onClick={() => setEventCategoryFilter('all')}
                  className={`rounded-lg px-2.5 py-1 transition-colors ${
                    eventCategoryFilter === 'all'
                      ? 'bg-white/10 font-medium text-white'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Todos
                </button>
                <button
                  onClick={() => setEventCategoryFilter('login')}
                  className={`rounded-lg px-2.5 py-1 transition-colors ${
                    eventCategoryFilter === 'login'
                      ? 'bg-blue-500/20 font-medium text-blue-300'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Autenticación
                </button>
                <button
                  onClick={() => setEventCategoryFilter('lock')}
                  className={`rounded-lg px-2.5 py-1 transition-colors ${
                    eventCategoryFilter === 'lock'
                      ? 'bg-red-500/20 font-medium text-red-300'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Bloqueos
                </button>
                <button
                  onClick={() => setEventCategoryFilter('admin')}
                  className={`rounded-lg px-2.5 py-1 transition-colors ${
                    eventCategoryFilter === 'admin'
                      ? 'bg-purple-500/20 font-medium text-purple-300'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Gestión Cuentas
                </button>
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-[var(--cx-line)]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                  <tr>
                    <th className="px-4 py-3">Fecha y Hora</th>
                    <th className="px-4 py-3">Usuario Imputado</th>
                    <th className="px-4 py-3">Evento / Acción</th>
                    <th className="px-4 py-3">Origen (IP)</th>
                    <th className="px-4 py-3">Detalle Técnico</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--cx-line)]">
                  {loadingEvents ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        Cargando registro de auditoría...
                      </td>
                    </tr>
                  ) : filteredEvents.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        No hay eventos registrados para el filtro seleccionado.
                      </td>
                    </tr>
                  ) : (
                    filteredEvents.map((ev: SecurityEvent, idx: number) => (
                      <tr key={idx} className="transition-colors hover:bg-[var(--cx-raised)]">
                        <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[var(--cx-muted)]">
                          {ev.at || '-'}
                        </td>
                        <td className="px-4 py-2.5 font-mono font-medium text-[var(--cx-ink)]">
                          {ev.account || 'Sistema'}
                        </td>
                        <td className="px-4 py-2.5">
                          <span
                            className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                              ev.event.toLowerCase().includes('fail') ||
                              ev.event.toLowerCase().includes('block')
                                ? 'bg-red-500/20 text-red-800 dark:text-red-400'
                                : ev.event.toLowerCase().includes('success') ||
                                    ev.event.toLowerCase().includes('login')
                                  ? 'bg-emerald-500/20 text-emerald-800 dark:text-emerald-400'
                                  : 'bg-[var(--cx-raised)] text-[var(--cx-ink)]'
                            }`}
                          >
                            {ev.event}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 font-mono text-[var(--cx-muted)]">{ev.origin || '-'}</td>
                        <td
                          className="max-w-xs [overflow-wrap:anywhere] px-4 py-2.5 text-[var(--cx-ink)]"
                          title={ev.detail}
                        >
                          {ev.detail || '-'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </GlassCardContent>
        )}

        {/* Tab 3: Bloqueo de IPs */}
        {activeTab === 'ips' && (
          <GlassCardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <p className="text-xs text-gray-400">
                Direcciones IP bloqueadas por actividad sospechosa o fuerza bruta en la VPS
              </p>
              <button
                onClick={() => setIsIpModalOpen(true)}
                className="flex items-center gap-1.5 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
              >
                <Plus className="h-4 w-4" />
                <span>Bloquear IP Manualmente</span>
              </button>
            </div>

            <div className="overflow-x-auto rounded-xl border border-[var(--cx-line)]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[11px] font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
                  <tr>
                    <th className="px-4 py-3">Dirección IP</th>
                    <th className="px-4 py-3">Bloqueado Hasta</th>
                    <th className="px-4 py-3 text-center">Acción</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--cx-line)]">
                  {loadingIps ? (
                    <tr>
                      <td colSpan={3} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        Cargando IPs...
                      </td>
                    </tr>
                  ) : !ipBlocks || ipBlocks.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="px-4 py-8 text-center text-[var(--cx-muted)]">
                        No hay direcciones IP bloqueadas activamente.
                      </td>
                    </tr>
                  ) : (
                    ipBlocks.map((ip: IpBlock) => (
                      <tr key={ip.ip} className="transition-colors hover:bg-[var(--cx-raised)]">
                        <td className="px-4 py-3 font-mono font-bold text-red-800 dark:text-red-400">{ip.ip}</td>
                        <td className="px-4 py-3 font-mono text-[var(--cx-muted)]">
                          {new Date(ip.until * 1000).toLocaleString('es-CL')}
                        </td>
                        <td className="px-4 py-3 text-center">
                          <button
                            onClick={() => {
                              void handleUnblockIp(ip.ip);
                            }}
                            disabled={unblockIpMutation.isPending}
                            className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-800 dark:text-emerald-300 transition-colors hover:bg-emerald-500/20"
                          >
                            <Unlock className="h-3.5 w-3.5" />
                            <span>Desbloquear IP</span>
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </GlassCardContent>
        )}
      </GlassCard>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="Registrar trabajador o cuenta"
        size="md"
        closeOnOverlayClick={false}
        closeOnEscape={!createAccountMutation.isPending}
        showCloseButton={!createAccountMutation.isPending}
      >
        {formError && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            <AlertCircle className="h-4 w-4 flex-shrink-0" />
            <span>{formError}</span>
          </div>
        )}

        {formSuccess && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
            <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
            <span>{formSuccess}</span>
          </div>
        )}

        <form
          onSubmit={(e) => {
            void handleCreateAccount(e);
          }}
          className="space-y-4"
        >
          <div>
            <label
              htmlFor="new-user-name"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Nombre de Usuario *
            </label>
            <input
              id="new-user-name"
              type="text"
              value={newUser.name}
              onChange={(e) => setNewUser({ ...newUser, name: e.target.value })}
              placeholder="ej. j.perez"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
          </div>

          <div>
            <label
              htmlFor="new-user-rut"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              RUT del Trabajador (Opcional, con formato chileno)
            </label>
            <input
              id="new-user-rut"
              type="text"
              value={newUser.rut}
              onChange={(e) => setNewUser({ ...newUser, rut: formatRut(e.target.value) })}
              placeholder="ej. 12.345.678-5"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
            />
          </div>

          <div>
            <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]">
              Perfil del sistema *
            </span>
            <GlassSelect
              options={roleOptions}
              value={newUser.role}
              onValueChange={(val) => setNewUser({ ...newUser, role: val as UserRole })}
            />
          </div>

          <div>
            <label
              htmlFor="new-user-password"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Contraseña (Mínimo 12 caracteres) *
            </label>
            <input
              id="new-user-password"
              type="password"
              value={newUser.password}
              onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
              placeholder="••••••••••••"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
              minLength={12}
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[var(--cx-line)] pt-4">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="rounded-lg border border-[var(--cx-line)] bg-white/5 px-4 py-2 text-xs font-medium text-[var(--cx-muted)] hover:bg-white/10 hover:text-white"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={createAccountMutation.isPending}
              className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
            >
              {createAccountMutation.isPending ? 'Creando...' : 'Crear Cuenta'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={isIpModalOpen}
        onClose={() => setIsIpModalOpen(false)}
        title="Bloquear dirección IP"
        size="sm"
        closeOnOverlayClick={false}
        closeOnEscape={!blockIpMutation.isPending}
        showCloseButton={!blockIpMutation.isPending}
      >
        <p className="mb-4 text-xs text-[var(--cx-muted)]">La dirección IP será rechazada en todas las solicitudes a la API por 8 horas.</p>

        {ipFormError && (
          <div className="mb-3 rounded-lg border border-red-500/30 bg-red-500/10 p-2 text-xs text-red-300">
            {ipFormError}
          </div>
        )}

        <form
          onSubmit={(e) => {
            void handleBlockIp(e);
          }}
          className="space-y-4"
        >
          <div>
            <label
              htmlFor="block-ip-address"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
            >
              Dirección IP IPv4
            </label>
            <input
              id="block-ip-address"
              type="text"
              value={newIp}
              onChange={(e) => setNewIp(e.target.value)}
              placeholder="ej. 192.168.1.100"
              className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
              required
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsIpModalOpen(false)}
              className="rounded-lg border border-[var(--cx-line)] bg-white/5 px-4 py-2 text-xs font-medium text-[var(--cx-muted)] hover:bg-white/10 hover:text-white"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={blockIpMutation.isPending}
              className="rounded-lg border border-red-500/40 bg-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:bg-red-500 disabled:opacity-50"
            >
              {blockIpMutation.isPending ? 'Bloqueando...' : 'Confirmar Bloqueo'}
            </button>
          </div>
        </form>
      </Modal>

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
    </div>
  );
}
