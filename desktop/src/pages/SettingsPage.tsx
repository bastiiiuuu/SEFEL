import {
  Monitor,
  Sun,
  Moon,
  Palette,
  Server,
  Building,
  Database,
  Download,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  Info,
  ShieldCheck,
} from 'lucide-react';
import { useState } from 'react';
import { exportFile } from '../services/fileExport';
import type { NativeExportResult } from '../services/fileExport';
import { ExportConfirmationDialog } from '../components/ui/ExportConfirmationDialog';
import { useCompany, useSaveCompany } from '../hooks/useQueries';
import { useThemeStore } from '../stores/themeStore';
import { useAuth } from '../hooks/useAuth';
import * as api from '../services/api';
import { GlassCard, GlassCardHeader, GlassCardContent } from '../components/ui/GlassCard';
import { GlassDialog } from '../components/ui/GlassDialog';
import { GlassSelect } from '../components/ui/GlassSelect';
import { formatRut } from '../utils/rut';

const densityOptions = [
  { value: 'compact', label: 'Compacta', description: 'Mayor densidad de filas por pantalla' },
  {
    value: 'comfortable',
    label: 'Cómoda (Estándar)',
    description: 'Espaciado equilibrado para trabajo diario',
  },
  { value: 'spacious', label: 'Espaciosa', description: 'Máxima legibilidad y confort táctil' },
];

export function SettingsPage() {
  const {
    theme,
    setTheme,
    tableDensity,
    setTableDensity,
    transparencyEnabled,
    setTransparencyEnabled,
    animationsEnabled,
    setAnimationsEnabled,
  } = useThemeStore();
  const { permissions } = useAuth();

  // API Server State
  const [apiUrl] = useState(() => api.getApiBaseUrl());
  const [serverStatus, setServerStatus] = useState<string | null>(null);
  const [serverVersion, setServerVersion] = useState<string | null>(null);
  const [isCheckingServer, setIsCheckingServer] = useState(false);

  // Company Form State
  const { data: company } = useCompany();
  const saveCompanyMutation = useSaveCompany();
  const [localCompany, setLocalCompany] = useState<{
    name?: string;
    taxId?: string;
    email?: string;
    phone?: string;
    address?: string;
  }>({});

  const companyForm = {
    name: localCompany.name ?? company?.name ?? '',
    taxId: localCompany.taxId ?? company?.tax_id ?? '',
    email: localCompany.email ?? company?.email ?? '',
    phone: localCompany.phone ?? company?.phone ?? '',
    address: localCompany.address ?? company?.address ?? '',
  };

  const [companyStatus, setCompanyStatus] = useState<{ error?: string; success?: string } | null>(
    null
  );

  // Backup State
  const [isBackingUp, setIsBackingUp] = useState(false);
  const [backupStatus, setBackupStatus] = useState<{ error?: string; success?: string } | null>(
    null
  );
  const [exportResult, setExportResult] = useState<NativeExportResult | null>(null);
  const [isExportDialogOpen, setIsExportDialogOpen] = useState(false);

  const handleTestConnection = async () => {
    setIsCheckingServer(true);
    setServerStatus(null);
    try {
      api.setApiBaseUrl(apiUrl);
      const health = await api.healthCheck();
      setServerVersion(health.version);
      setServerStatus(
        health.compatible
          ? `Conectado: ${health.service} versión ${health.version} · Funciones sujetas a la versión instalada`
          : `Incompatible: ${health.message || health.version}`
      );
    } catch (err) {
      setServerVersion(null);
      setServerStatus(`Error de conexión: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setIsCheckingServer(false);
    }
  };

  const handleSaveCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    setCompanyStatus(null);
    try {
      await saveCompanyMutation.mutateAsync({
        name: companyForm.name.trim(),
        taxId: companyForm.taxId.trim(),
        email: companyForm.email.trim(),
        phone: companyForm.phone.trim(),
        address: companyForm.address.trim(),
      });
      setCompanyStatus({ success: 'Datos de la empresa guardados correctamente.' });
    } catch (err) {
      setCompanyStatus({ error: err instanceof Error ? err.message : 'Error al guardar empresa.' });
    }
  };

  const handleDownloadBackup = async () => {
    setIsBackingUp(true);
    setBackupStatus(null);
    try {
      const backupBytes = await api.backup();
      const fileName = `SEFEL_Backup_${new Date().toISOString().split('T')[0]}.sqlite3`;
      const res = await exportFile(fileName, backupBytes, 'application/octet-stream');
      if (res.cancelled) {
        setBackupStatus(null);
        return;
      }
      setExportResult(res);
      setIsExportDialogOpen(true);
      setBackupStatus({ success: 'Copia de seguridad descargada exitosamente con huella SHA-256.' });
    } catch (err) {
      setBackupStatus({ error: err instanceof Error ? err.message : 'Error al generar respaldo.' });
    } finally {
      setIsBackingUp(false);
    }
  };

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

  return (
    <div className="max-w-5xl space-y-6">
      {/* Header */}
      <div>
        <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-gray-900 dark:text-white">
          Configuración del Sistema
        </h2>
        <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
          Preferencias de diseño Glass, densidad visual, conexión con la VPS central y datos de la
          empresa
        </p>
      </div>

      {/* Grid: Settings Sections */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {/* 1. Apariencia y Diseño Glass */}
        <GlassCard>
          <GlassCardHeader
            title={
              <div className="flex items-center gap-2">
                <Palette className="h-4 w-4 text-red-500 dark:text-red-400" />
                <span className="text-gray-900 dark:text-gray-100">Apariencia & Diseño Glassmorphism</span>
              </div>
            }
            subtitle="Modo visual y efectos translúcidos"
          />
          <GlassCardContent className="space-y-5">
            <div>
              <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300">
                Tema de la Aplicación
              </span>
              <div className="grid grid-cols-3 gap-2">
                <button
                  type="button"
                  onClick={() => setTheme('light')}
                  className={`flex flex-col items-center gap-2 rounded-xl border p-3 text-xs font-medium transition-all ${
                    theme === 'light'
                      ? 'border-red-500/50 bg-red-600/10 font-semibold text-red-700 shadow-sm dark:bg-red-600/20 dark:text-white'
                      : 'border-gray-200 bg-white/60 text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:border-white/8 dark:bg-white/5 dark:text-gray-400 dark:hover:text-white'
                  }`}
                >
                  <Sun className="h-4 w-4 text-amber-500 dark:text-amber-400" />
                  <span>Modo Claro</span>
                </button>

                <button
                  type="button"
                  onClick={() => setTheme('dark')}
                  className={`flex flex-col items-center gap-2 rounded-xl border p-3 text-xs font-medium transition-all ${
                    theme === 'dark'
                      ? 'border-red-500/50 bg-red-600/10 font-semibold text-red-700 shadow-sm dark:bg-red-600/20 dark:text-white'
                      : 'border-gray-200 bg-white/60 text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:border-white/8 dark:bg-white/5 dark:text-gray-400 dark:hover:text-white'
                  }`}
                >
                  <Moon className="h-4 w-4 text-blue-500 dark:text-blue-400" />
                  <span>Modo Oscuro</span>
                </button>

                <button
                  type="button"
                  onClick={() => setTheme('system')}
                  className={`flex flex-col items-center gap-2 rounded-xl border p-3 text-xs font-medium transition-all ${
                    theme === 'system'
                      ? 'border-red-500/50 bg-red-600/10 font-semibold text-red-700 shadow-sm dark:bg-red-600/20 dark:text-white'
                      : 'border-gray-200 bg-white/60 text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:border-white/8 dark:bg-white/5 dark:text-gray-400 dark:hover:text-white'
                  }`}
                >
                  <Monitor className="h-4 w-4 text-gray-500 dark:text-gray-300" />
                  <span>Del Sistema</span>
                </button>
              </div>
            </div>

            <div>
              <GlassSelect
                label="Densidad de Tablas y Espaciado"
                options={densityOptions}
                value={tableDensity}
                onValueChange={(val) =>
                  setTableDensity(val as 'compact' | 'comfortable' | 'spacious')
                }
              />
            </div>

            <div className="border-gray-200 space-y-3 border-t pt-2 dark:border-white/8">
              <div className="flex cursor-pointer items-center justify-between">
                <label htmlFor="toggle-transparency" className="cursor-pointer">
                  <span className="block text-xs font-semibold text-gray-800 dark:text-gray-200">
                    Efectos Translúcidos (Glass)
                  </span>
                  <span className="block text-[11px] text-gray-500 dark:text-gray-400">
                    Difuminado y refracción en paneles
                  </span>
                </label>
                <input
                  id="toggle-transparency"
                  type="checkbox"
                  checked={transparencyEnabled}
                  onChange={(e) => setTransparencyEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 bg-white text-red-600 focus:ring-red-500 dark:border-white/20 dark:bg-slate-900"
                />
              </div>

              <div className="flex cursor-pointer items-center justify-between">
                <label htmlFor="toggle-animations" className="cursor-pointer">
                  <span className="block text-xs font-semibold text-gray-800 dark:text-gray-200">
                    Animaciones Fluidas
                  </span>
                  <span className="block text-[11px] text-gray-500 dark:text-gray-400">
                    Transiciones suaves de interfaz
                  </span>
                </label>
                <input
                  id="toggle-animations"
                  type="checkbox"
                  checked={animationsEnabled}
                  onChange={(e) => setAnimationsEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 bg-white text-red-600 focus:ring-red-500 dark:border-white/20 dark:bg-slate-900"
                />
              </div>
            </div>
          </GlassCardContent>
        </GlassCard>

        {/* 2. Conectividad con Servidor Central */}
        <GlassCard>
          <GlassCardHeader
            title={
              <div className="flex items-center gap-2">
                <Server className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <span className="text-gray-900 dark:text-gray-100">Servidor Central & Conectividad</span>
              </div>
            }
            subtitle="Punto de acceso API Python y estado de la red"
          />
          <GlassCardContent className="space-y-4">
            <div>
              <label
                htmlFor="settings-api-url"
                className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
              >
                URL del Servidor Central (HTTPS)
              </label>
              <input
                id="settings-api-url"
                type="text"
                value={apiUrl}
                readOnly
                disabled
                className="w-full rounded-lg border border-gray-300 bg-gray-50 px-3 py-2 font-mono text-sm text-gray-800 focus:outline-none dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-80"
              />
              <p className="mt-1 text-[11px] text-gray-500 dark:text-gray-400">
                La aplicación utiliza transporte nativo HTTP de Tauri con validación estricta TLS y capacidades restringidas.
              </p>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => {
                  void handleTestConnection();
                }}
                disabled={isCheckingServer}
                className="flex items-center gap-2 rounded-xl border border-gray-200 bg-gray-100 px-4 py-2 text-xs font-semibold text-gray-800 transition-colors hover:bg-gray-200 dark:border-white/10 dark:bg-white/5 dark:text-white dark:hover:bg-white/10 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${isCheckingServer ? 'animate-spin text-red-500' : ''}`}
                />
                <span>{isCheckingServer ? 'Verificando...' : 'Comprobar Conexión'}</span>
              </button>
            </div>

            {serverStatus && (
              <div
                className={`flex items-center gap-2 rounded-xl border p-3 text-xs ${
                  serverStatus.startsWith('Conectado')
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                    : 'border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-300'
                }`}
              >
                {serverStatus.startsWith('Conectado') ? (
                  <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                ) : (
                  <AlertCircle className="h-4 w-4 flex-shrink-0" />
                )}
                <span>{serverStatus}</span>
              </div>
            )}
          </GlassCardContent>
        </GlassCard>

        {/* 3. Datos de la Empresa (Membrete de Presupuestos) */}
        <div className="md:col-span-2">
          <GlassCard>
            <GlassCardHeader
              title={
                <div className="flex items-center gap-2">
                  <Building className="h-4 w-4 text-blue-500 dark:text-blue-400" />
                  <span className="text-gray-900 dark:text-gray-100">Datos Corporativos de la Empresa</span>
                </div>
              }
              subtitle="Membrete legal, RUT institucional y datos de contacto en presupuestos emitidos"
            />
            <GlassCardContent>
              {companyStatus?.error && (
                <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-300">
                  <AlertCircle className="h-4 w-4 flex-shrink-0" />
                  <span>{companyStatus.error}</span>
                </div>
              )}
              {companyStatus?.success && (
                <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                  <span>{companyStatus.success}</span>
                </div>
              )}

              <form
                onSubmit={(e) => {
                  void handleSaveCompany(e);
                }}
                className="space-y-4"
              >
                <fieldset disabled={!permissions.company || saveCompanyMutation.isPending} className="space-y-4">
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div>
                      <label
                        htmlFor="company-name"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        Razón Social / Nombre Comercial *
                      </label>
                      <input
                        id="company-name"
                        type="text"
                        value={companyForm.name}
                        onChange={(e) => setLocalCompany({ ...localCompany, name: e.target.value })}
                        placeholder="SEFEL Ingeniería y Construcción SpA"
                        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-60"
                        required
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="company-taxid"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        RUT Institucional *
                      </label>
                      <input
                        id="company-taxid"
                        type="text"
                        value={companyForm.taxId}
                        onChange={(e) =>
                          setLocalCompany({ ...localCompany, taxId: formatRut(e.target.value) })
                        }
                        placeholder="76.123.456-7"
                        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 font-mono text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-60"
                        required
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="company-email"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        Correo Electrónico Oficial
                      </label>
                      <input
                        id="company-email"
                        type="email"
                        value={companyForm.email}
                        onChange={(e) => setLocalCompany({ ...localCompany, email: e.target.value })}
                        placeholder="contacto@sefel.cl"
                        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-60"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="company-phone"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        Teléfono Casa Matriz
                      </label>
                      <input
                        id="company-phone"
                        type="text"
                        value={companyForm.phone}
                        onChange={(e) => setLocalCompany({ ...localCompany, phone: e.target.value })}
                        placeholder="+56 2 2345 6789"
                        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-60"
                      />
                    </div>

                    <div className="md:col-span-2">
                      <label
                        htmlFor="company-address"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        Dirección Legal y Comercial
                      </label>
                      <input
                        id="company-address"
                        type="text"
                        value={companyForm.address}
                        onChange={(e) =>
                          setLocalCompany({ ...localCompany, address: e.target.value })
                        }
                        placeholder="Av. Providencia 1234, Oficina 601, Santiago"
                        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white disabled:opacity-60"
                      />
                    </div>
                  </div>

                  <div className="flex items-center justify-between border-t border-gray-200 pt-3 dark:border-white/10">
                    {!permissions.company ? (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400/80">
                        Modificación de datos corporativos reservada para Cargo Mayor.
                      </p>
                    ) : (
                      <span />
                    )}
                    {permissions.company && (
                      <button
                        type="submit"
                        disabled={saveCompanyMutation.isPending}
                        className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                      >
                        {saveCompanyMutation.isPending ? 'Guardando...' : 'Guardar Datos de la Empresa'}
                      </button>
                    )}
                  </div>
                </fieldset>
              </form>
            </GlassCardContent>
          </GlassCard>
        </div>

        {/* 4. Respaldo y Mantenimiento */}
        <div className="md:col-span-2">
          <GlassCard>
            <GlassCardHeader
              title={
                <div className="flex items-center gap-2">
                  <Database className="h-4 w-4 text-amber-500 dark:text-amber-400" />
                  <span className="text-gray-900 dark:text-gray-100">Respaldo & Mantenimiento de Datos</span>
                </div>
              }
              subtitle="Exportación de base de datos segura con diálogo nativo Guardar como y verificación SHA-256"
            />
            <GlassCardContent className="space-y-4">
              {backupStatus?.error && (
                <div className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-300">
                  <AlertCircle className="h-4 w-4 flex-shrink-0" />
                  <span>{backupStatus.error}</span>
                </div>
              )}
              {backupStatus?.success && (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                  <span>{backupStatus.success}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h4 className="text-xs font-bold text-gray-900 dark:text-white">Descargar Copia de Seguridad</h4>
                  <p className="mt-0.5 text-[11px] text-gray-500 dark:text-gray-400">
                    Descarga un volcado íntegro y sanitizado de la base de datos mediante diálogo nativo Guardar como.
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <button
                    type="button"
                    onClick={() => {
                      void handleDownloadBackup();
                    }}
                    disabled={isBackingUp || !permissions.backup}
                    className="flex items-center gap-2 rounded-xl border border-gray-200 bg-gray-100 px-4 py-2 text-xs font-semibold text-gray-800 transition-colors hover:bg-gray-200 dark:border-white/10 dark:bg-white/5 dark:text-white dark:hover:bg-white/10 disabled:opacity-50"
                  >
                    <Download className="h-4 w-4 text-amber-500 dark:text-amber-400" />
                    <span>{isBackingUp ? 'Generando copia...' : 'Descargar Respaldo'}</span>
                  </button>
                  {!permissions.backup && (
                    <span className="text-[10px] text-amber-600 dark:text-amber-400/80">
                      Descarga de respaldos reservada para Cargo Mayor
                    </span>
                  )}
                </div>
              </div>
            </GlassCardContent>
          </GlassCard>
        </div>

        {/* 5. Acerca de SEFEL (Metadatos Oficiales de Auditoría) */}
        <div className="md:col-span-2">
          <GlassCard>
            <GlassCardHeader
              title={
                <div className="flex items-center gap-2">
                  <Info className="h-4 w-4 text-red-500 dark:text-red-400" />
                  <span className="text-gray-900 dark:text-gray-100">Acerca de SEFEL Ingeniería & Construcción</span>
                </div>
              }
              subtitle="Trazabilidad técnica, versión del cliente, identificador de compilación y estado operativo"
            />
            <GlassCardContent>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 text-xs">
                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Versión del Cliente</span>
                  <span className="mt-1 block font-mono font-bold text-gray-900 dark:text-white">
                    v{typeof __BUILD_VERSION__ !== 'undefined' ? __BUILD_VERSION__ : '2.0.0'} (Release Windows x64)
                  </span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Identificador de Compilación</span>
                  <span className="mt-1 block font-mono font-bold text-gray-900 dark:text-white truncate" title={typeof __BUILD_ID__ !== 'undefined' ? __BUILD_ID__ : 'SEFEL-2.0.0'}>
                    {typeof __BUILD_ID__ !== 'undefined' ? __BUILD_ID__ : 'SEFEL-2.0.0-PROD-20261128'}
                  </span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Commit Git</span>
                  <span className="mt-1 block font-mono font-bold text-red-600 dark:text-red-400 truncate" title={typeof __BUILD_COMMIT__ !== 'undefined' ? __BUILD_COMMIT__ : 'develop/frontend'}>
                    {typeof __BUILD_COMMIT__ !== 'undefined' ? __BUILD_COMMIT__ : 'develop/frontend'}
                  </span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Fecha de Compilación</span>
                  <span className="mt-1 block font-mono font-bold text-gray-900 dark:text-white truncate">
                    {typeof __BUILD_DATE__ !== 'undefined' ? __BUILD_DATE__ : '2026-11-28'}
                  </span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Servidor Backend Central</span>
                  <span className="mt-1 block font-mono font-bold text-emerald-600 dark:text-emerald-400">{serverVersion ? `SEFEL ${serverVersion}` : 'Comprueba la conexión para consultar la versión'}</span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 dark:border-white/8 dark:bg-white/5">
                  <span className="block text-[11px] font-medium text-gray-500 dark:text-gray-400">Entorno y Base de Datos</span>
                  <span className="mt-1 block font-bold text-gray-900 dark:text-white">Servicio central SEFEL</span>
                </div>

                <div className="rounded-xl border border-gray-200 bg-white/60 p-3 sm:col-span-2 lg:col-span-3 dark:border-white/8 dark:bg-white/5">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
                    <div>
                      <span className="font-semibold text-gray-900 dark:text-white">Seguridad & Certificación Digital:</span>{' '}
                      <span className="text-gray-600 dark:text-gray-300">
                        La conexión central utiliza HTTPS con validación TLS. La firma del instalador se verifica en las propiedades del archivo.
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </GlassCardContent>
          </GlassCard>
        </div>
      </div>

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

      {/* Export Confirmation Dialog with SHA-256 */}
      <ExportConfirmationDialog
        isOpen={isExportDialogOpen}
        onClose={() => setIsExportDialogOpen(false)}
        result={exportResult}
        title="Copia de Seguridad Exportada"
      />
    </div>
  );
}
