import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { APIError, getProjectAssignments, setProjectAssignment } from '../services/api';

export function ProjectAssignmentsPanel({ projectId }: { projectId: number }) {
  const cache = useQueryClient();
  const key = ['project-assignments', projectId] as const;
  const records = useQuery({ queryKey: key, queryFn: () => getProjectAssignments(projectId) });
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const change = useMutation({
    mutationFn: ({
      workerId,
      assigned,
      revision,
    }: {
      workerId: number;
      assigned: boolean;
      revision: string;
    }) => setProjectAssignment(projectId, workerId, assigned, revision),
    onMutate: () => {
      setMessage('');
      setError('');
    },
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: key });
      setMessage('Acceso actualizado.');
    },
    onError: async (cause) => {
      if (cause instanceof APIError && cause.status === 409) {
        await cache.invalidateQueries({ queryKey: key });
        setError('Las asignaciones cambiaron. Revisa la lista antes de volver a guardar.');
      } else {
        setError(cause instanceof Error ? cause.message : 'No se pudo actualizar el acceso.');
      }
    },
  });
  const revision = records.data?.revision;
  const disabled = change.isPending || records.isFetching || records.isError || !revision;

  return (
    <section
      aria-label="Asignaciones del proyecto"
      className="mt-4 min-h-0 flex-1 space-y-3 overflow-y-auto rounded-xl bg-[var(--cx-panel)] p-4 text-[var(--cx-ink)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold">Jefes de Terreno</h4>
        <button
          type="button"
          disabled={records.isFetching || change.isPending}
          onClick={() => void records.refetch()}
          className="rounded border border-[var(--cx-line)] px-3 py-1 text-xs"
        >
          Actualizar asignaciones
        </button>
      </div>
      {records.isPending && (
        <p role="status" className="text-sm">
          Consultando asignaciones…
        </p>
      )}
      {records.isError && (
        <p role="alert" className="text-sm">
          No se pudieron consultar las asignaciones. {records.error.message}
        </p>
      )}
      {records.data && !revision && (
        <p role="alert" className="text-sm">
          El servidor no devolvió una revisión. La edición permanece deshabilitada.
        </p>
      )}
      {message && (
        <p role="status" className="text-sm">
          {message}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
      {records.data?.rows.length === 0 && (
        <p className="text-sm">No hay Jefes de Terreno activos.</p>
      )}
      <ul className="divide-y divide-[var(--cx-line)]">
        {records.data?.rows.map((worker) => (
          <li
            key={worker.worker_id}
            className="flex flex-wrap items-center justify-between gap-2 py-2"
          >
            <p className="text-sm">
              {worker.first_name} {worker.last_name}{' '}
              <span className="text-[var(--cx-muted)]">
                · {worker.assigned ? 'Con acceso' : 'Sin acceso'}
              </span>
            </p>
            <button
              type="button"
              disabled={disabled}
              aria-label={`${worker.assigned ? 'Revocar' : 'Asignar'} acceso a ${worker.first_name} ${worker.last_name}`}
              onClick={() => {
                if (!revision || change.isPending) return;
                change.mutate({
                  workerId: worker.worker_id,
                  assigned: worker.assigned === 0,
                  revision,
                });
              }}
              className="rounded border border-[var(--cx-line)] px-3 py-1 text-xs disabled:opacity-50"
            >
              {worker.assigned ? 'Revocar acceso' : 'Asignar acceso'}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
