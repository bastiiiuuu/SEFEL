import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GlassCardContent } from '../components/ui/GlassCard';
import { useAuth } from '../hooks/useAuth';
import {
  APIError,
  getActiveSessions,
  getSessionPolicy,
  revokeSession,
  setSessionPolicy,
} from '../services/api';

type SessionChange =
  { sessionId: string; revision: string } | { idleSeconds: number; revision: string };

const sessionKey = ['active-sessions'] as const;
const policyKey = ['session-policy'] as const;
const control =
  'rounded-lg border border-[var(--cx-line)] bg-[var(--cx-panel)] px-3 py-1.5 text-xs disabled:opacity-50';

export function SessionsPanel() {
  const owner = useAuth().user?.role === 'Administrador principal';
  const cache = useQueryClient();
  const sessions = useQuery({ queryKey: sessionKey, queryFn: getActiveSessions });
  const policy = useQuery({ queryKey: policyKey, queryFn: getSessionPolicy, enabled: owner });
  const [draft, setDraft] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const refresh = async () => {
    await Promise.all([
      cache.invalidateQueries({ queryKey: sessionKey }),
      cache.invalidateQueries({ queryKey: policyKey }),
    ]);
  };
  const write = useMutation({
    mutationFn: async (change: SessionChange) => {
      if ('sessionId' in change) {
        await revokeSession(change.sessionId, change.revision);
      } else {
        await setSessionPolicy(change.idleSeconds, change.revision);
      }
    },
    onMutate: () => {
      setError('');
      setNotice('');
    },
    onSuccess: async (_result, change) => {
      if ('idleSeconds' in change) setDraft(null);
      setSelected(null);
      await refresh();
      setNotice('Cambio confirmado por el servidor.');
    },
    onError: async (cause) => {
      if (cause instanceof APIError && cause.status === 409) {
        setSelected(null);
        await refresh();
        setError('La revisión cambió. Revisa el estado antes de volver a confirmar.');
      } else {
        setError(cause instanceof Error ? cause.message : 'No se pudo guardar el cambio.');
      }
    },
  });
  const setting = owner && policy.isSuccess ? policy.data : undefined;
  const idle = draft ?? String(setting?.value.idle_seconds ?? '');
  const revision = sessions.isSuccess ? sessions.data.revision : null;
  const canRevoke = Boolean(revision) && !write.isPending && !sessions.isFetching;

  return (
    <GlassCardContent className="space-y-4 text-sm text-[var(--cx-ink)]">
      <h3 className="font-semibold">Sesiones activas</h3>
      {sessions.isPending && <p role="status">Consultando sesiones…</p>}
      {sessions.isError && (
        <p role="alert">
          {sessions.error instanceof APIError && sessions.error.status === 404
            ? 'El servidor aún no ofrece la administración de sesiones.'
            : 'No se pudieron consultar las sesiones.'}
        </p>
      )}
      {setting && (
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            if (setting.revision && !write.isPending && !policy.isFetching) {
              write.mutate({ idleSeconds: Number(idle), revision: setting.revision });
            }
          }}
        >
          <label className="grid gap-1">
            Inactividad en segundos
            <input
              type="number"
              required
              min={setting.value.min_idle_seconds}
              max={setting.value.max_idle_seconds}
              step={1}
              value={idle}
              onChange={(event) => setDraft(event.target.value)}
              className={control}
            />
          </label>
          <button
            type="submit"
            className={control}
            disabled={!setting.revision || write.isPending || policy.isFetching}
          >
            Guardar inactividad
          </button>
          <p className="text-xs text-[var(--cx-muted)]">
            Duración máxima desde el inicio de sesión: {setting.value.absolute_seconds / 60} min.
          </p>
        </form>
      )}
      {owner && policy.isError && <p role="status">Política de inactividad no disponible.</p>}
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {sessions.isSuccess && sessions.data.rows.length === 0 && <p>No hay sesiones activas.</p>}
      {sessions.isSuccess && !revision && (
        <p role="status">El servidor no devolvió una revisión para revocar sesiones.</p>
      )}
      <ul className="divide-y divide-[var(--cx-line)]">
        {sessions.isSuccess &&
          sessions.data.rows.map((session) => (
            <li
              key={session.session_id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div>
                <p className="font-medium">{session.account}</p>
                <p className="text-xs text-[var(--cx-muted)]">
                  {session.device || 'Dispositivo sin identificar'} · Última actividad{' '}
                  {session.last_activity
                    ? new Date(session.last_activity * 1000).toLocaleString('es-CL')
                    : 'no disponible'}
                </p>
              </div>
              {selected === session.session_id ? (
                <div className="flex gap-2">
                  <button
                    type="button"
                    className={control}
                    onClick={() => setSelected(null)}
                    disabled={write.isPending}
                  >
                    Cancelar revocación
                  </button>
                  <button
                    type="button"
                    className={control}
                    disabled={!canRevoke}
                    onClick={() => {
                      if (canRevoke && revision)
                        write.mutate({ sessionId: session.session_id, revision });
                    }}
                  >
                    Confirmar revocación
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  className={control}
                  disabled={!canRevoke}
                  onClick={() => setSelected(session.session_id)}
                >
                  Revocar sesión
                </button>
              )}
            </li>
          ))}
      </ul>
    </GlassCardContent>
  );
}
