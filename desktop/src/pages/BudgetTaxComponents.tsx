import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import * as api from '../services/api';

type Treatment = 'creditable_included' | 'full_cost';

export function BudgetTaxComponents({ budgetId, account, revision, readOnly, blocked, reload, onLockChange }: {
  budgetId: number; account: string; revision: string | null; readOnly: boolean; blocked: boolean;
  reload: (revision: string) => Promise<boolean>; onLockChange: (locked: boolean) => void;
}) {
  const marker = `sefel-tax-pending:${api.getApiBaseUrl()}:${account}:${budgetId}`;
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(() => {
    try { return localStorage.getItem(marker) === '1'; } catch { return true; }
  });
  const [message, setMessage] = useState('');
  const saving = useRef(false);
  useEffect(() => { onLockChange(busy || uncertain); }, [busy, uncertain, onLockChange]);
  useEffect(() => () => onLockChange(false), [onLockChange]);
  const query = useQuery({ queryKey: ['budget-tax-components', account, budgetId],
    queryFn: () => api.getBudgetTaxComponents(budgetId), retry: false });
  const coherent = !!revision && query.data?.revision === revision;

  async function refresh() {
    const result = await query.refetch();
    const fresh = result.data?.revision;
    if (result.isError || !fresh || !(await reload(fresh))) throw new Error('No se pudo confirmar la revisión.');
  }
  async function save(resourceId: number, value: Treatment | 'Mano de obra' | 'Ingeniería', kind: 'tax' | 'category' = 'tax') {
    if (saving.current || busy || blocked || readOnly || uncertain || !coherent || !revision) return;
    saving.current = true; setBusy(true); setMessage('');
    let attempted = false;
    try {
      localStorage.setItem(marker, '1');
      if (localStorage.getItem(marker) !== '1') throw new Error('No se pudo proteger el cambio.');
      setUncertain(true);
      attempted = true;
      if (kind === 'category' && (value === 'Mano de obra' || value === 'Ingeniería')) {
        await api.setBudgetComponentCategory(budgetId, resourceId, value, revision);
      } else if (kind === 'tax' && (value === 'creditable_included' || value === 'full_cost')) {
        await api.setBudgetComponentTax(budgetId, resourceId, value, revision);
      } else throw new Error('Selección inválida.');
      await refresh();
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar el cambio.');
      setUncertain(false);
      setMessage('Tratamiento guardado.');
    } catch {
      if (attempted) {
        setUncertain(true);
        setMessage('No se pudo confirmar el cambio. Actualiza y revisa los costos antes de continuar.');
      } else {
        setMessage('No se pudo proteger el cambio en este dispositivo. No se envió la modificación.');
      }
    } finally { saving.current = false; setBusy(false); }
  }
  async function review() {
    if (saving.current) return;
    saving.current = true; setBusy(true);
    try { await refresh(); localStorage.removeItem(marker); if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar.'); setUncertain(false); setMessage('Datos actualizados. Revisa los tratamientos.'); }
    catch { setMessage('No se pudo actualizar el presupuesto. Inténtalo nuevamente.'); }
    finally { saving.current = false; setBusy(false); }
  }
  if (query.isPending) return <p role="status">Cargando costos…</p>;
  if (query.isError) return <p role="alert">No se pudieron cargar los costos. <button type="button" onClick={() => { void query.refetch(); }}>Reintentar</button></p>;
  const pending = query.data.components.filter(component => !component.tax_treatment || (component.category === 'Mano de obra' && component.cost_category === null)).length;
  if (query.data.components.length === 0 && coherent && !uncertain && !message) return null;
  return <section aria-label="IVA de los costos" className="mt-4 rounded-xl border border-[var(--cx-line)] p-4 text-sm">
    {!coherent && <p role="alert">El presupuesto cambió. Actualiza los datos antes de editar.</p>}
    {message && <p role={uncertain ? 'alert' : 'status'}>{message}</p>}
    {uncertain && !message && <p role="alert">Hay un cambio sin confirmar. Actualiza y revisa los costos antes de continuar.</p>}
    {uncertain && <button type="button" disabled={busy} onClick={() => { void review(); }} className="underline">Actualizar y revisar costos</button>}
    <details>
      <summary className="cursor-pointer font-semibold">Revisar IVA de los costos {pending > 0 && <span className="ml-2 font-normal text-[var(--cx-muted)]">· {pending} {pending === 1 ? 'recurso pendiente' : 'recursos pendientes'}</span>}</summary>
      <p className="mt-2 text-[var(--cx-muted)]">Por defecto, SEFEL estima IVA recuperable en materiales y costo completo en los demás recursos. Ajusta las excepciones: la aplicación no comprueba facturas ni determina el derecho a crédito fiscal. Las elecciones se recuerdan.</p>
      {query.data.components.length === 0 && <p className="mt-2">Agrega partidas para revisar sus recursos.</p>}
      {query.data.components.map(component => <div key={component.id} className="mt-3 rounded-lg bg-[var(--cx-raised)] p-3">
      <label className="block"><span>{component.name} · {component.category}</span>
      <select aria-label={`Tratamiento de IVA: ${component.name}`} value={component.tax_treatment ?? ''}
        disabled={blocked || readOnly || busy || uncertain || !coherent}
        onChange={event => { const value = event.target.value; if (value === 'creditable_included' || value === 'full_cost') void save(component.id, value); }}
        className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1">
        <option value="" disabled>Seleccionar tratamiento</option>
        <option value="creditable_included">Precio incluye IVA recuperable</option>
        <option value="full_cost">Precio completo es costo</option>
      </select></label>
      {component.category === 'Mano de obra' && <label className="block">Tipo de costo: {component.name}
        <select aria-label={`Tipo de costo: ${component.name}`} value={component.cost_category === null ? '' : component.cost_category ?? 'Mano de obra'}
          disabled={blocked || readOnly || busy || uncertain || !coherent}
          onChange={event => { const value = event.target.value; if (value === 'Mano de obra' || value === 'Ingeniería') void save(component.id, value, 'category'); }}
          className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1">
          <option value="" disabled>Revisar clasificación</option><option value="Mano de obra">Mano de obra</option><option value="Ingeniería">Ingeniería</option>
        </select>
      </label>}
      </div>)}
    </details>
  </section>;
}
