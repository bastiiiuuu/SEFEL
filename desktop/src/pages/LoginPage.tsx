import { PasswordResetForm } from './PasswordResetForm';
import { ContextHelp } from '../components/ui/ContextHelp';
import { RegistrationForm } from './RegistrationForm';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { useDarkTheme, useThemeStore } from '../stores/themeStore';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  User,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  Server,
  CheckCircle2,
  RefreshCw,
  Sun,
  Moon,
  ShieldAlert,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import * as api from '../services/api';

export function LoginPage() {
  const navigate = useNavigate();
  const { login, isLoading } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [secondFactor, setSecondFactor] = useState('');
  const [registering, setRegistering] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<{ message: string; type?: string } | null>(null);
  const [capsLock, setCapsLock] = useState<boolean | null>(null);
  const [numLock, setNumLock] = useState<boolean | null>(null);

  useEffect(() => {
    let generation = 0;
    function refresh() {
      const current = ++generation;
      if (!isTauri()) return;
      void invoke<[boolean, boolean] | null>('keyboard_locks')
        .then((locks) => {
          if (generation !== current || !locks) return;
          setCapsLock(locks[0]);
          setNumLock(locks[1]);
        })
        .catch(() => {});
    }
    function update(event: KeyboardEvent) {
      generation++;
      setCapsLock(event.getModifierState('CapsLock'));
      setNumLock(event.getModifierState('NumLock'));
    }
    refresh();
    window.addEventListener('focus', refresh);
    window.addEventListener('keydown', update);
    window.addEventListener('keyup', update);
    return () => {
      generation++;
      window.removeEventListener('focus', refresh);
      window.removeEventListener('keydown', update);
      window.removeEventListener('keyup', update);
    };
  }, []);

  // Server health & connection state
  const [healthStatus, setHealthStatus] = useState<api.HealthInfo | null>(null);
  const [isHealthLoading, setIsHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [healthErrorCode, setHealthErrorCode] = useState<api.APIError['code']>();

  // Server configuration modal/panel
  const [showServerConfig, setShowServerConfig] = useState(false);
  const [apiUrl, setApiUrl] = useState(() => api.getApiBaseUrl());
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);
  const [isTesting, setIsTesting] = useState(false);

  const setTheme = useThemeStore((state) => state.setTheme);
  const isDark = useDarkTheme();
  const setIsDark = (value: boolean) => setTheme(value ? 'dark' : 'light');

  // Probe server health on load
  useEffect(() => {
    let isMounted = true;
    api
      .healthCheck()
      .then((health) => {
        if (!isMounted) return;
        setHealthStatus(health);
        setHealthErrorCode(undefined);
        if (!health.compatible) {
          setHealthError(health.message || 'Servidor con versión incompatible');
        }
      })
      .catch((err: unknown) => {
        if (!isMounted) return;
        const msg = err instanceof Error ? err.message : String(err);
        setHealthStatus(null);
        setHealthErrorCode(err instanceof api.APIError ? err.code : undefined);
        setHealthError(msg);
      })
      .finally(() => {
        if (!isMounted) return;
        setIsHealthLoading(false);
      });
    return () => {
      isMounted = false;
    };
  }, []);

  const handleTestConnection = async (url = apiUrl, persist = true) => {
    setIsTesting(true);
    setTestResult(null);
    try {
      const normalized = api.normalizeApiUrl(url);
      if (persist) api.setApiBaseUrl(normalized);
      setApiUrl(normalized);
      const health = await api.healthCheck();
      setHealthStatus(health);
      setHealthErrorCode(undefined);
      setHealthError(health.compatible ? null : health.message || 'Servidor con versión incompatible');
      if (health.compatible) {
        setTestResult({
          success: true,
          message: `Conectado a ${health.service} (${health.version}) · Funciones sujetas a la versión instalada`,
        });
      } else {
        setTestResult({
          success: false,
          message: `Incompatible: ${health.message || health.version}`,
        });
      }
    } catch (err) {
      setHealthStatus(null);
      setHealthErrorCode(err instanceof api.APIError ? err.code : undefined);
      setHealthError(err instanceof Error ? err.message : String(err));
      setTestResult({
        success: false,
        message: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleResetDefaultUrl = () => {
    api.setApiBaseUrl(null);
    const def = api.getApiBaseUrl();
    setApiUrl(def);
    void handleTestConnection(def, false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!username.trim()) {
      setError({ message: 'Ingrese su nombre de usuario', type: 'validation' });
      return;
    }
    if (!password) {
      setError({ message: 'Ingrese su contraseña', type: 'validation' });
      return;
    }

    try {
      await login(username.trim(), password, secondFactor.trim());
      void navigate('/dashboard');
    } catch (err) {
      if (err instanceof api.APIError) {
        setError({ message: err.message, type: err.code || 'API_ERROR' });
      } else {
        setError({
          message: err instanceof Error ? err.message : 'Error inesperado al iniciar sesión',
          type: 'UNKNOWN',
        });
      }
    }
  };

  return (
    <div className="cx-login relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-[#F1F2F4] font-sans transition-colors duration-200 selection:bg-red-500 selection:text-white dark:bg-[#121416]">
      {/* Background Architectural Grid & Gradients */}
      <div className="pointer-events-none absolute inset-0 z-0">
        {/* Subtle Architectural Grid Pattern */}
        <div
          className="absolute inset-0 opacity-[0.05] dark:opacity-[0.08]"
          style={{
            backgroundImage: `
              linear-gradient(to right, #707780 1px, transparent 1px),
              linear-gradient(to bottom, #707780 1px, transparent 1px)
            `,
            backgroundSize: '48px 48px',
          }}
        />

        {/* Ambient Architectural Structural Glows */}
        <div className="absolute -left-32 -top-32 h-96 w-96 rounded-full bg-red-600/10 blur-[128px] dark:bg-red-600/15" />
        <div className="absolute -right-32 top-1/2 h-[30rem] w-[30rem] rounded-full bg-slate-500/10 blur-[140px] dark:bg-blue-600/10" />
      </div>

      {/* Top Bar Utilities: Theme Toggle & Server Health Indicator */}
      <div className="fixed right-4 top-4 z-50 flex items-center gap-2.5">
        {/* Theme Toggle Button */}
        <button
          type="button"
          onClick={() => setIsDark(!isDark)}
          className="rounded-xl border border-slate-200/80 bg-white/70 p-2 text-gray-600 shadow-sm backdrop-blur-md transition-all hover:scale-105 hover:text-gray-900 dark:border-white/10 dark:bg-white/5 dark:text-gray-300 dark:hover:text-white"
          aria-label={isDark ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro'}
          title={isDark ? 'Modo claro' : 'Modo oscuro'}
        >
          {isDark ? (
            <Sun className="h-4 w-4 text-amber-400" />
          ) : (
            <Moon className="h-4 w-4 text-slate-700" />
          )}
        </button>
      </div>

      {/* Central Glassmorphism Login Container */}
      <div className="relative z-10 mx-4 w-full max-w-[400px] py-4">
        <div className="mb-2 flex justify-end text-slate-700 dark:text-slate-200">
          <ContextHelp pathname="/login" />
        </div>
        <div className="rounded-3xl border border-slate-200/80 bg-white/80 p-6 shadow-2xl backdrop-blur-2xl transition-all dark:border-white/10 dark:bg-[#191C1F]/85 sm:p-7">
          {/* Official SEFEL Logo & Header */}
          <div className="mb-5 flex flex-col items-center text-center">
            <div className="relative mb-3 flex items-center justify-center">
              <div className="flex items-center justify-center rounded-2xl border border-slate-200/60 bg-white px-5 py-2 shadow-md dark:border-white/10">
                <img
                  src="/logo.png"
                  alt="SEFEL Ingeniería & Construcción"
                  className="h-[54px] w-auto max-w-[160px] object-contain"
                />
              </div>
            </div>

            <p className="text-xs font-medium text-gray-500 dark:text-gray-400">
              Sistema Centralizado de Presupuestos y Control
            </p>

            {/* In-Card Real-Time Connection Status Indicator */}
            <div className="mt-2.5 flex items-center justify-center">
              {isHealthLoading ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/20 bg-amber-500/10 px-3 py-1 text-[11px] font-medium text-amber-600 dark:text-amber-400">
                  <RefreshCw className="h-3 w-3 animate-spin" />
                  <span>Verificando conexión con servidor...</span>
                </span>
              ) : healthStatus && healthStatus.compatible ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-[11px] font-medium text-emerald-700 shadow-sm dark:text-emerald-400">
                  <span className="relative flex h-2 w-2">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75"></span>
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500"></span>
                  </span>
                  <span>Servidor Central {healthStatus.version} · Conectado</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-red-500/20 bg-red-500/10 px-3 py-1 text-[11px] font-medium text-red-600 dark:text-red-400">
                  <WifiOff className="h-3 w-3 text-red-500" />
                  <span>{healthStatus && !healthStatus.compatible ? 'Servidor incompatible. Revisa la configuración.' : healthErrorCode === 'INCOMPATIBLE' ? 'Respuesta inesperada del servidor. Revisa la configuración.' : healthErrorCode === 'CERTIFICATE' ? 'No se pudo verificar la seguridad del servidor.' : healthErrorCode === 'SERVER_ERROR' ? 'El servidor no pudo responder. Intenta nuevamente.' : 'Sin conexión. Revisa tu red.'}</span>
                </span>
              )}
            </div>
          </div>

          {/* Error Notice */}
          {error && (
            <div
              className={`mb-5 flex items-start gap-3 rounded-xl border p-3.5 text-xs transition-all ${
                error.type === 'UNAUTHORIZED'
                  ? 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300'
                  : 'border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-300'
              }`}
              role="alert"
            >
              {error.type === 'CERTIFICATE' ? (
                <ShieldAlert className="mt-0.5 h-4 w-4 flex-shrink-0" />
              ) : error.type === 'CONNECTION' ? (
                <WifiOff className="mt-0.5 h-4 w-4 flex-shrink-0" />
              ) : (
                <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
              )}
              <div className="flex-1">
                <p className="mb-0.5 font-semibold">
                  {error.type === 'UNAUTHORIZED'
                    ? 'No se pudo iniciar sesión'
                    : error.type === 'CONNECTION'
                      ? 'Error de comunicación'
                      : error.type === 'CERTIFICATE'
                        ? 'Seguridad de conexión'
                        : 'Aviso de inicio de sesión'}
                </p>
                <p className="leading-relaxed opacity-90">{error.message}</p>
              </div>
            </div>
          )}

          {/* Form */}
          {resetting ? (
            <PasswordResetForm onBack={() => setResetting(false)} />
          ) : registering ? (
            <RegistrationForm
              capsLock={capsLock}
              numLock={numLock}
              onBack={() => setRegistering(false)}
            />
          ) : (
            <form
              onSubmit={(e) => {
                void handleSubmit(e);
              }}
              className="space-y-4"
            >
              {/* Username Input with fixed padding */}
              <div>
                <label
                  htmlFor="username"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                >
                  Usuario o RUT Chileno
                </label>
                <div className="relative">
                  <div className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 dark:text-gray-500">
                    <User className="h-4 w-4" />
                  </div>
                  <input
                    id="username"
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    style={{ paddingLeft: '2.6rem' }}
                    className="w-full rounded-xl border border-gray-300/80 bg-white/70 py-2.5 pr-4 text-sm text-gray-900 placeholder-gray-400 shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-red-600/70 dark:border-slate-700 dark:bg-slate-800/80 dark:text-white dark:placeholder-gray-500"
                    placeholder="Usuario o RUT (ej. admin o 12.345.678-5)"
                    autoComplete="username"
                    spellCheck={false}
                    autoCorrect="off"
                    autoCapitalize="none"
                    disabled={isLoading}
                  />
                </div>
              </div>

              {/* Password Input with fixed padding */}
              <div>
                <label
                  htmlFor="password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                >
                  Contraseña
                </label>
                <div className="relative">
                  <div className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 dark:text-gray-500">
                    <Lock className="h-4 w-4" />
                  </div>
                  <input
                    id="password"
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    style={{ paddingLeft: '2.6rem', paddingRight: '2.75rem' }}
                    className="w-full rounded-xl border border-gray-300/80 bg-white/70 py-2.5 text-sm text-gray-900 placeholder-gray-400 shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-red-600/70 dark:border-slate-700 dark:bg-slate-800/80 dark:text-white dark:placeholder-gray-500"
                    placeholder="Ingrese su contraseña"
                    autoComplete="current-password"
                    disabled={isLoading}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-gray-400 transition-colors hover:text-gray-600 dark:hover:text-gray-300"
                    aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>

                {capsLock && (
                  <p className="mt-1.5 flex items-center gap-1.5 text-[11px] font-medium text-amber-600 dark:text-amber-400">
                    <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-amber-500/20 text-[9px] font-bold text-amber-600 dark:text-amber-400">
                      !
                    </span>
                    Bloq Mayús activado
                  </p>
                )}
              </div>

              {numLock !== null && (
                <p className="text-xs text-gray-600 dark:text-gray-300">
                  Bloq Num {numLock ? 'activado' : 'desactivado'}
                </p>
              )}
              <details open={secondFactor !== '' || undefined} className="text-sm">
                <summary>Segundo factor para cuentas administrativas</summary>
                <input
                  className="mt-2 block w-full rounded p-2 text-slate-900 dark:text-slate-100"
                  aria-label="Código de autenticación o recuperación"
                  autoComplete="one-time-code"
                  maxLength={32}
                  type="password"
                  value={secondFactor}
                  onChange={(event) => setSecondFactor(event.target.value)}
                />
              </details>
              {/* Submit Button */}
              <div className="pt-2">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-red-700 to-red-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-red-700/25 transition-all hover:from-red-600 hover:to-red-500 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isLoading ? (
                    <>
                      <RefreshCw className="h-4 w-4 animate-spin" />
                      <span>Verificando credenciales...</span>
                    </>
                  ) : (
                    <span>Iniciar sesión</span>
                  )}
                </button>
              </div>
            </form>
          )}
          {!registering && !resetting && (
            <button
              type="button"
              className="mt-2 text-sm underline"
              onClick={() => setRegistering(true)}
            >
              Solicitar acceso
            </button>
          )}

          {!registering && !resetting && <button type="button" className="mt-2 block text-sm underline" onClick={() => setResetting(true)}>Restablecer contraseña</button>}

          {/* Server Settings Accordion */}
          <div className="mt-6 border-t border-gray-200/60 pt-4 dark:border-slate-800/80">
            <button
              type="button"
              onClick={() => setShowServerConfig(!showServerConfig)}
              className="flex w-full items-center justify-center gap-1.5 text-xs font-medium text-gray-500 transition-colors hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200"
            >
              <Server className="h-3.5 w-3.5" />
              <span>Configuración de Servidor Central</span>
            </button>

            {showServerConfig && (
              <div className="animate-in fade-in mt-3 space-y-2.5 rounded-xl border border-gray-200 bg-slate-50 p-3.5 text-xs duration-200 dark:border-slate-700 dark:bg-slate-800/50">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="api-url-input"
                    className="font-medium text-gray-700 dark:text-gray-300"
                  >
                    Dirección API HTTPS:
                  </label>
                  <button
                    type="button"
                    onClick={handleResetDefaultUrl}
                    disabled={isTesting}
                    className="text-[11px] text-red-600 hover:underline dark:text-red-400"
                  >
                    Restablecer
                  </button>
                </div>

                <div className="flex gap-1.5">
                  <input
                    id="api-url-input"
                    type="text"
                    value={apiUrl}
                    readOnly={!import.meta.env.DEV}
                    onChange={(e) => setApiUrl(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 bg-white px-2.5 py-1.5 font-mono text-[11px] text-gray-900 focus:outline-none focus:ring-1 focus:ring-red-500 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
                    placeholder="https://sefel.example.invalid/v1"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      void handleTestConnection();
                    }}
                    disabled={isTesting}
                    className="whitespace-nowrap rounded-lg bg-gray-200 px-3 py-1.5 text-[11px] font-semibold text-gray-800 transition-colors hover:bg-gray-300 dark:bg-slate-700 dark:text-gray-200 dark:hover:bg-slate-600"
                  >
                    {isTesting ? 'Probando...' : 'Probar'}
                  </button>
                </div>

                {testResult && (
                  <p
                    className={`flex items-start gap-1.5 text-[11px] ${
                      testResult.success
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : 'text-amber-600 dark:text-amber-400'
                    }`}
                  >
                    {testResult.success ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                    ) : (
                      <AlertCircle className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                    )}
                    <span className="leading-tight">{testResult.message}</span>
                  </p>
                )}

                {healthError && !testResult && (
                  <p className="flex items-start gap-1 text-[11px] text-red-500">
                    <WifiOff className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                    <span>{healthError}</span>
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Footer Versions */}
          <div className="mt-5 flex items-center justify-center gap-2 text-center text-[11px] text-gray-500 dark:text-gray-400">
            <span>Cliente SEFEL 2.0.0</span>
            <span>•</span>
            <span className="text-gray-500">
              {healthStatus ? `Servidor ${healthStatus.version}` : 'Modo Central'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
