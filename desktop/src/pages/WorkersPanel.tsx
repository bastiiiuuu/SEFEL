import { useAuth } from '../hooks/useAuth';
import { Modal } from '../components/ui/Modal';
import { getAuthToken, issuePasswordReset } from '../services/api';
import { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { GlassCardContent } from '../components/ui/GlassCard';
import { GlassDialog } from '../components/ui/GlassDialog';
import {
  getWorkerRecords,
  reviewWorker,
  type WorkerAction,
  type WorkerProfile,
  type WorkerRecord,
} from '../services/api';

const labels: Record<WorkerRecord['state'], string> = {
  authorized: 'Autorizado',
  revoked: 'Revocado',
  pending: 'Pendiente',
  rejected: 'Rechazado',
  active: 'Activo',
  disabled: 'Desactivado',
};

export function WorkersPanel() {
  const { user, token } = useAuth();
  const owner = user?.role === 'Administrador principal';
  const records = useQuery({ queryKey: ['worker-records'], queryFn: getWorkerRecords });
  const cache = useQueryClient();
  const inFlight = useRef(false);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('all');
  const [profile, setProfile] = useState('all');
  const [selected, setSelected] = useState<{ row: WorkerRecord; action: WorkerAction } | null>(
    null
  );
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [resetCode, setResetCode] = useState<{ code: string; expires_at: number; session: string | null } | null>(null);
  const [roles, setRoles] = useState<Record<number, WorkerProfile>>({});
  const rows = (records.data ?? []).filter(
    ({ state }) => state !== 'authorized' && state !== 'revoked'
  );
  const term = search.trim().toLowerCase();
  const matches = rows.filter(
    (row) =>
      (status === 'all' || row.state === status) &&
      (profile === 'all' || (row.role ?? '') === profile) &&
      (row.rut.toLowerCase().includes(term.replaceAll('.', '')) ||
      [row.first_name, row.last_name, row.email]
        .join(' ')
        .toLowerCase()
        .includes(term))
  );

  async function execute(operation: () => Promise<void>) {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError('');
    try {
      // Refresh the live revision immediately before this administrative action.
      const latest = await records.refetch();
      if (latest.isError) throw latest.error;
      await operation();
      await cache.invalidateQueries({ queryKey: ['worker-records'] });
      await cache.invalidateQueries({ queryKey: ['accounts'] });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'No fue posible completar la operación.');
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  const change = (row: WorkerRecord, action: WorkerAction) => setSelected({ row, action });

  async function confirmChange() {
    if (!selected) return;
    const { row, action } = selected;
    const role =
      action === 'approve' || action === 'role'
        ? (roles[row.id] ?? row.role ?? undefined)
        : undefined;
    setSelected(null);
    await execute(async () => {
      await reviewWorker(row.id, action, role);
    });
  }

  return (<>
    <Modal isOpen={resetCode !== null && resetCode.session === token} onClose={() => setResetCode(null)} title="Código de restablecimiento">
      <p>Entregue este código al trabajador por un canal privado. Caduca en 15 minutos y solo puede usarse una vez. Al cerrar esta ventana no volverá a mostrarse.</p>
      <output className="mt-3 block break-all rounded border border-[var(--cx-line)] p-3" aria-label="Código de restablecimiento">{resetCode?.code}</output>
    </Modal>

    <GlassCardContent className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">Solicitudes y trabajadores</h3>
        <button
          type="button"
          className="rounded-lg border border-[var(--cx-line)] px-3 py-2 text-sm"
          disabled={records.isFetching || busy}
          onClick={() => void records.refetch()}
        >
          {records.isFetching ? 'Consultando…' : 'Actualizar solicitudes'}
        </button>
      </header>
      {records.data && (
        <p className="text-sm">
          {rows.length} expedientes · {rows.filter((row) => row.state === 'active').length} activos
          · {rows.filter((row) => row.state === 'pending').length} pendientes ·{' '}
          {rows.filter((row) => row.state === 'disabled').length} desactivados ·{' '}
          {rows.filter((row) => row.state === 'rejected').length} rechazados
        </p>
      )}
      {(error || records.isError) && (
        <p role="alert" className="text-sm">
          {error || records.error?.message}
        </p>
      )}
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,2fr)_repeat(2,minmax(0,1fr))]">
        <label className="text-sm">
          Buscar trabajador
          <input
            className="mt-1 block w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-[var(--cx-ink)]"
            placeholder="Nombre, RUT o correo"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <label className="text-sm">
          Estado
          <select
            className="mt-1 block w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-[var(--cx-ink)]"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="all">Todos los estados</option>
            {(['pending', 'active', 'disabled', 'rejected'] as const).map((state) => (
              <option key={state} value={state}>
                {labels[state]}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Perfil
          <select
            className="mt-1 block w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-[var(--cx-ink)]"
            value={profile}
            onChange={(e) => setProfile(e.target.value)}
          >
            <option value="all">Todos los perfiles</option>
            <option value="">Sin perfil</option>
            <option value="Administrador">Administrador técnico</option>
            <option>Cargo Mayor</option>
            <option>Jefe de Terreno</option>
          </select>
        </label>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-sm">
          <thead className="border-b border-[var(--cx-line)] bg-[var(--cx-raised)] text-[var(--cx-muted)]">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">
                RUT
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                Trabajador
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                Fecha de solicitud
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                Estado
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                Perfil
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                Acciones
              </th>
            </tr>
          </thead>
          <tbody>
            {matches.map((row) => (
              <tr key={row.id} className="border-b border-[var(--cx-line)] last:border-b-0">
                <td className="px-3 py-2.5 align-top">{row.rut}</td>
                <td className="px-3 py-2.5 align-top">
                  {[row.first_name, row.last_name].filter(Boolean).join(' ') || '—'}
                  {row.email && <span className="block break-all text-xs">{row.email}</span>}
                </td>
                <td className="px-3 py-2.5 align-top">
                  {row.created_at ? row.created_at.slice(0, 10) : '—'}
                </td>
                <td className="px-3 py-2.5 align-top">{labels[row.state]}</td>
                <td className="px-3 py-2.5 align-top">
                  {(row.state === 'pending' || row.state === 'active') &&
                  (owner || row.role !== 'Administrador') ? (
                    <select
                      aria-label={'Perfil de ' + row.rut}
                      value={roles[row.id] ?? row.role ?? ''}
                      onChange={(event) =>
                        setRoles({
                          ...roles,
                          [row.id]:
                            event.target.value === 'Cargo Mayor'
                              ? 'Cargo Mayor'
                              : owner && event.target.value === 'Administrador'
                                ? 'Administrador'
                                : 'Jefe de Terreno',
                        })
                      }
                    >
                      <option value="" disabled>
                        Seleccionar perfil
                      </option>
                      <option>Jefe de Terreno</option>
                      <option>Cargo Mayor</option>
                      {owner && <option value="Administrador">Administrador técnico</option>}
                    </select>
                  ) : (
                    row.role || '—'
                  )}
                </td>
                <td className="px-3 py-2.5 align-top">
                  <div className="flex flex-wrap gap-3">
                    {row.state === 'pending' && (
                      <>
                        <button
                          type="button"
                          disabled={busy || !roles[row.id]}
                          onClick={() => change(row, 'approve')}
                        >
                          Aprobar
                        </button>
                        <button type="button" disabled={busy} onClick={() => change(row, 'reject')}>
                          Rechazar
                        </button>
                      </>
                    )}
                    {row.state === 'active' && (owner || row.role !== 'Administrador') && (
                      <>
                        {row.account !== user?.name && <button type="button" disabled={busy} onClick={() => { void (async () => { if (inFlight.current) return; inFlight.current = true; setBusy(true); setError(''); try { const latest = await records.refetch(); if (latest.isError) throw latest.error; const session = token; const issued = await issuePasswordReset(row.id); if (getAuthToken() === session) setResetCode({ ...issued, session }); } catch (problem) { setError(problem instanceof Error ? problem.message : 'No se pudo generar el código.'); } finally { setBusy(false); inFlight.current = false; } })(); }}>Restablecer contraseña</button>}
                        <button type="button" disabled={busy} onClick={() => change(row, 'role')}>
                          Asignar perfil
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => change(row, 'disable')}
                        >
                          Desactivar
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => change(row, 'revoke_sessions')}
                        >
                          Revocar sesiones
                        </button>
                      </>
                    )}
                    {row.state === 'disabled' && (owner || row.role !== 'Administrador') && (
                      <button type="button" disabled={busy} onClick={() => change(row, 'enable')}>
                        Activar
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!matches.length && !records.isError && (
        <p className="text-sm">
          {records.isPending ? 'Consultando trabajadores…' : 'No hay expedientes para mostrar.'}
        </p>
      )}
      <GlassDialog
        isOpen={selected !== null}
        onClose={() => setSelected(null)}
        onConfirm={confirmChange}
        title="Confirmar cambio de acceso"
        description={
          selected
            ? 'Se aplicará el cambio solicitado al expediente de ' + selected.row.rut + '.'
            : ''
        }
        confirmText="Aplicar cambio"
      />
    </GlassCardContent>
  </>
  );
}
