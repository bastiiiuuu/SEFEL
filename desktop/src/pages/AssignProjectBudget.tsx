import { useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useBudgetSummaries } from '../hooks/useQueries';
import * as api from '../services/api';

export function AssignProjectBudget({ projectId, onAssigned }: { projectId: number; onAssigned: () => void }) {
  const budgets = useBudgetSummaries();
  const cache = useQueryClient();
  const [selected, setSelected] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [uncertain, setUncertain] = useState(false);
  const sending = useRef(false);

  async function assign() {
    const id = Number(selected);
    if (sending.current || !Number.isSafeInteger(id) || id <= 0 || uncertain) return;
    sending.current = true;
    setBusy(true);
    setMessage('');
    let attempted = false;
    try {
      const revision = await api.getRevision();
      attempted = true;
      await api.assignProjectBudget(projectId, id, revision);
      await cache.invalidateQueries({ queryKey: ['projects'] });
      onAssigned();
    } catch (error) {
      if (attempted) {
        setUncertain(true);
        setMessage('No se pudo confirmar el resultado. Cierra y vuelve a abrir el proyecto para revisar si el presupuesto quedó asignado.');
      } else {
        setMessage(error instanceof Error ? error.message : 'No se pudo consultar el servidor.');
      }
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  return <section className="mt-3 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-3 text-sm">
    <h4 className="font-semibold">Asignar presupuesto existente</h4>
    <p className="mt-1 text-[var(--cx-muted)]">Selecciona un presupuesto que aún no pertenezca a otro proyecto.</p>
    {budgets.isError && <p role="alert">No se pudieron cargar los presupuestos.</p>}
    <label className="mt-2 block" htmlFor="project-base-budget">Presupuesto base</label>
    <select id="project-base-budget" value={selected} onChange={(event) => setSelected(event.target.value)} disabled={busy || uncertain || budgets.isLoading || budgets.isError} className="mt-1 max-w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2">
      <option value="">Seleccionar…</option>
      {(budgets.data ?? []).map((budget) => <option key={budget.id} value={budget.id}>{budget.code} · {budget.project} · {budget.status}</option>)}
    </select>
    <button type="button" disabled={!selected || busy || uncertain} onClick={() => { void assign(); }} className="ml-2 rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">{busy ? 'Asignando…' : 'Asignar'}</button>
    {message && <p role="alert" className="mt-2">{message}</p>}
  </section>;
}
