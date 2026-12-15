import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import * as api from '../services/api';
import { useBudgetSummaries } from '../hooks/useQueries';

export function ProjectBudgetLinks({ projectId, baseBudgetId }: { projectId: number; baseBudgetId: number }) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState('');
  const links = useQuery({ queryKey: ['project-budget-links', projectId], queryFn: () => api.getProjectBudgetLinks(projectId) });
  const budgets = useBudgetSummaries();
  const mutation = useMutation({
    mutationFn: async (budgetId: number) => api.linkProjectBudget(projectId, budgetId, await api.getRevision()),
    onSuccess: async (_, budgetId) => {
      setSelected('');
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['project-budget-links', projectId] }),
        queryClient.invalidateQueries({ queryKey: ['budget-project', budgetId] }),
      ]);
    },
  });
  const options = (budgets.data ?? []).filter((b) => b.id !== baseBudgetId && !links.data?.some((item) => item.id === b.id));
  return <section className="my-3 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-3 text-[var(--cx-ink)]">
    <h4 className="font-semibold">Presupuestos adicionales</h4>
    <p className="my-1 text-xs text-[var(--cx-muted)]">La asociación permite consultar el presupuesto desde este proyecto; no cambia su presupuesto base ni sus costos.</p>
    {links.isLoading && <p>Cargando asociaciones…</p>}
    {links.isError && <p role="alert">No se pudieron consultar las asociaciones.</p>}
    {links.data && (links.data.length ? <ul>{links.data.map((item) => <li key={item.id}><Link className="underline decoration-red-500 underline-offset-2 focus-visible:outline focus-visible:outline-2" to="/budgets" state={{ search: item.code }}>{item.code} · {item.project}</Link> · {item.status}</li>)}</ul> : <p>No hay presupuestos adicionales asociados.</p>)}
    <label className="mt-2 block" htmlFor="project-budget-link">Seleccionar presupuesto</label>
    <select id="project-budget-link" value={selected} onChange={(event) => setSelected(event.target.value)} className="mt-1 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2">
      <option value="">Seleccionar…</option>{options.map((b) => <option key={b.id} value={b.id}>{b.code} · {b.project} · {b.status}</option>)}
    </select>
    <button type="button" disabled={!selected || mutation.isPending || links.isError} onClick={() => mutation.mutate(Number(selected))} className="ml-2 rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Asociar</button>
    {mutation.isError && <p role="alert">{mutation.error instanceof Error ? mutation.error.message : 'No se pudo asociar el presupuesto.'}</p>}
    {mutation.isSuccess && <p role="status">Presupuesto asociado.</p>}
  </section>;
}
