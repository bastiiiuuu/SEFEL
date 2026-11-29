import { useAuth } from '../hooks/useAuth';
import { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { GlassCard } from '../components/ui/GlassCard';
import {
  authorizeWorker,
  getWorkerRecords,
  reviewWorker,
  type WorkerAction,
  type WorkerProfile,
  type WorkerRecord,
} from '../services/api';
import { validateRut } from '../utils/rut';

const labels: Record<WorkerRecord['state'], string> = {
  authorized: 'Autorizado',
  revoked: 'Revocado',
  pending: 'Pendiente',
  rejected: 'Rechazado',
  active: 'Activo',
  disabled: 'Desactivado',
};

export function WorkersPanel() {
  const owner = useAuth().user?.role === 'Administrador principal';
  const records = useQuery({ queryKey: ['worker-records'], queryFn: getWorkerRecords });
  const cache = useQueryClient();
  const inFlight = useRef(false);
  const [rut, setRut] = useState('');
  const [search, setSearch] = useState('');
  const [invite, setInvite] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [roles, setRoles] = useState<Record<number, WorkerProfile>>({});
  const rows = records.data ?? [];
  const matches = rows.filter((row) =>
    [row.rut, row.first_name, row.last_name]
      .join(' ')
      .toLowerCase()
      .includes(search.trim().toLowerCase())
  );

  async function execute(operation: () => Promise<void>) {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError('');
    setInvite('');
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

  const change = (row: WorkerRecord, action: WorkerAction) =>
    execute(async () => {
      const role =
        action === 'approve' || action === 'role'
          ? (roles[row.id] ?? row.role ?? 'Jefe de Terreno')
          : undefined;
      await reviewWorker(row.id, action, role);
    });

  return (
    <GlassCard className="space-y-4 p-5">
      <header>
        <h3 className="text-lg font-semibold">Trabajadores y RUT autorizados</h3>
      </header>
      {records.data && (
        <p className="text-sm">
          {rows.length} expedientes · {rows.filter((row) => row.state === 'active').length} activos
          · {rows.filter((row) => row.state === 'pending').length} pendientes ·{' '}
          {rows.filter((row) => row.state === 'disabled').length} desactivados ·{' '}
          {rows.filter((row) => row.invitation_active).length} invitaciones vigentes
        </p>
      )}
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!validateRut(rut)) {
            setError('Revisa el RUT y su dígito verificador.');
            return;
          }
          void execute(async () => {
            setInvite((await authorizeWorker(rut)).invitation);
            setRut('');
          });
        }}
      >
        <label className="text-sm">
          RUT a autorizar
          <input
            className="block rounded p-2"
            value={rut}
            onChange={(event) => setRut(event.target.value)}
            maxLength={15}
            required
          />
        </label>
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-[#a6252d] p-2 text-sm text-white"
        >
          Generar invitación
        </button>
      </form>
      {invite && (
        <div role="status" className="rounded border p-3 text-sm">
          Comparte este código en privado. Caduca en 24 horas y se muestra una sola vez.
          <p>
            <code>{invite}</code>
          </p>
          <button type="button" onClick={() => setInvite('')} className="underline">
            Ocultar código
          </button>
        </div>
      )}
      {(error || records.isError) && (
        <p role="alert" className="text-sm">
          {error || records.error?.message}
        </p>
      )}
      <label className="text-sm">
        Buscar trabajador
        <input
          className="ml-2 rounded p-2"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>
      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <thead>
            <tr>
              <th>RUT</th>
              <th>Trabajador</th>
              <th>Estado</th>
              <th>Perfil</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {matches.map((row) => (
              <tr key={row.id}>
                <td>{row.rut}</td>
                <td>{[row.first_name, row.last_name].filter(Boolean).join(' ') || '—'}</td>
                <td>
                  {row.state === 'authorized' && !row.invitation_active
                    ? 'Invitación vencida'
                    : labels[row.state]}
                </td>
                <td>
                  {(row.state === 'pending' || row.state === 'active') &&
                  (owner || row.role !== 'Administrador') ? (
                    <select
                      aria-label={'Perfil de ' + row.rut}
                      value={roles[row.id] ?? row.role ?? 'Jefe de Terreno'}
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
                      <option>Jefe de Terreno</option>
                      <option>Cargo Mayor</option>
                      {owner && <option value="Administrador">Administrador técnico</option>}
                    </select>
                  ) : (
                    row.role || '—'
                  )}
                </td>
                <td>
                  <div className="flex flex-wrap gap-3">
                    {row.state === 'authorized' && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void change(row, 'revoke')}
                      >
                        Revocar
                      </button>
                    )}
                    {row.state === 'pending' && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void change(row, 'approve')}
                        >
                          Aprobar
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void change(row, 'reject')}
                        >
                          Rechazar
                        </button>
                      </>
                    )}
                    {row.state === 'active' && (owner || row.role !== 'Administrador') && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void change(row, 'role')}
                        >
                          Asignar perfil
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void change(row, 'disable')}
                        >
                          Desactivar
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void change(row, 'revoke_sessions')}
                        >
                          Revocar sesiones
                        </button>
                      </>
                    )}
                    {row.state === 'disabled' && (owner || row.role !== 'Administrador') && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void change(row, 'enable')}
                      >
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
    </GlassCard>
  );
}
