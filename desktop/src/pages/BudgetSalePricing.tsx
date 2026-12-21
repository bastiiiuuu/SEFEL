import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import * as api from '../services/api';
import { formatMoney } from '../utils/money';
import { BudgetTaxComponents } from './BudgetTaxComponents';

const amount = /^\d{1,12}(?:[.,]\d{1,2})?$/;

export function BudgetSalePricing({ budgetId, revision, readOnly, blocked, account, reload, onLockChange }: {
  budgetId: number; revision: string | null; readOnly: boolean; blocked: boolean; account: string;
  reload: (expectedRevision: string) => Promise<boolean>;
  onLockChange: (locked: boolean) => void;
}) {
  const marker = `sefel-sale-pending:${api.getApiBaseUrl()}:${account}:${budgetId}`;
  const [uncertain, setUncertain] = useState(() => {
    try { return localStorage.getItem(marker) === '1'; }
    catch { return true; }
  });
  const [reviewed, setReviewed] = useState(false);
  const [editing, setEditing] = useState(false);
  const [gross, setGross] = useState('');
  const [overhead, setOverhead] = useState('');
  const [editRevision, setEditRevision] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [taxLocked, setTaxLocked] = useState(false);
  const [storageError, setStorageError] = useState(false);
  const saving = useRef(false);
  const reviewing = useRef(false);
  useEffect(() => {
    onLockChange(busy || uncertain || editing || taxLocked);
  }, [busy, uncertain, editing, taxLocked, onLockChange]);
  useEffect(() => () => onLockChange(false), [onLockChange]);
  const [message, setMessage] = useState('');
  const capabilities = useQuery({ queryKey: ['client-capabilities', account], queryFn: api.getClientCapabilities, retry: false });
  const pricingAvailable = capabilities.data?.includes('budget-sale-pricing-v1') === true;
  // No interpretar costos con IVA incluido como netos mientras el servidor no acredite su base tributaria.
  const supported = pricingAvailable && capabilities.data?.includes('budget-sale-pricing-tax-basis-v1') === true;
  const pricing = useQuery({ queryKey: ['budget-sale-pricing', account, budgetId], queryFn: () => api.getBudgetSalePricing(budgetId), enabled: supported, retry: false });
  const coherent = !!revision && pricing.data?.revision === revision;
  const { data: pricingData, refetch: refetchPricing } = pricing;
  const requestedRevision = useRef<string | null>(null);
  useEffect(() => {
    if (supported && revision && pricingData && pricingData.revision !== revision && requestedRevision.current !== revision) {
      requestedRevision.current = revision;
      void refetchPricing();
    }
  }, [supported, revision, pricingData, refetchPricing]);

  async function reconcile() {
    const [budget, lines, total, sale] = await Promise.all([
      api.getBudget(budgetId), api.getLines(budgetId), api.getTotalSnapshot(budgetId), pricing.refetch(),
    ]);
    const current = budget.revision;
    if (sale.isError || !current || budget.budget.id !== budgetId || lines.budgetId !== budgetId ||
        lines.revision !== current || total.revision !== current || total.total == null || sale.data?.revision !== current ||
        !(await reload(current))) throw new Error('No se pudo confirmar una revisión coherente.');
  }

  async function save() {
    if (saving.current || busy || blocked || uncertain || !coherent || !revision || editRevision !== revision || !amount.test(overhead) || (gross !== '' && !amount.test(gross))) return;
    saving.current = true; onLockChange(true); setBusy(true); setMessage('');
    let writeAttempted = false;
    try {
      localStorage.setItem(marker, '1');
      if (localStorage.getItem(marker) !== '1') throw new Error('No se pudo proteger la operación.');
      setUncertain(true);
      writeAttempted = true;
      await api.setBudgetSalePricing(budgetId, gross === '' ? null : gross.replace(',', '.'), overhead.replace(',', '.'), revision);
      await reconcile();
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar la operación.');
      setUncertain(false); setEditing(false); setMessage('Precio de venta guardado.');
    } catch {
      if (!writeAttempted) setMessage('No se pudo proteger la operación en este dispositivo. No se envió el cambio.');
      else setMessage('No se pudo confirmar el resultado. Actualiza y revisa los importes antes de volver a guardar.');
    } finally { saving.current = false; setBusy(false); }
  }

  async function review() {
    if (reviewing.current || saving.current || busy) return;
    reviewing.current = true;
    setBusy(true); setMessage(''); setReviewed(false);
    try { await reconcile(); setReviewed(true); setMessage('Revisa los importes y confirma que ya los comprobaste.'); }
    catch { setMessage('No se pudo actualizar una revisión coherente.'); }
    finally { reviewing.current = false; setBusy(false); }
  }

  function confirmReview() {
    try {
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar la revisión.');
      setStorageError(false); setUncertain(false); setEditing(false); setMessage('Revisión confirmada.');
    } catch {
      setStorageError(true);
    }
  }

  if (capabilities.isPending) return <p role="status">Comprobando precio de venta…</p>;
  if (capabilities.isError) return <p role="alert">No se pudo comprobar la compatibilidad del servidor. <button type="button" onClick={() => { void capabilities.refetch(); }} className="underline">Reintentar</button></p>;
  if (pricingAvailable && !supported) return <><p role="status" className="text-sm text-[var(--cx-muted)]">El precio de venta estará disponible cuando el servidor confirme la base tributaria de los costos.</p>{capabilities.data?.includes('budget-tax-components-v1') && <BudgetTaxComponents budgetId={budgetId} account={account} revision={revision} readOnly={readOnly} blocked={blocked} reload={reload} onLockChange={setTaxLocked} />}</>;
  if (!supported) return <p className="text-sm text-[var(--cx-muted)]">El precio de venta requiere una versión compatible del servidor.</p>;
  if (pricing.isError) return <p role="alert">No se pudo consultar el precio de venta. <button type="button" onClick={() => { void pricing.refetch(); }} className="underline">Reintentar</button></p>;
  if (!pricing.data) return <p role="status">Cargando precio de venta…</p>;
  if (!pricing.data.pricing) return <>
    <p role="status" className="mt-4 text-sm text-[var(--cx-muted)]">{readOnly ? 'Esta cotización histórica no tiene desglose de venta registrado.' : 'Para calcular el precio, revisa los costos pendientes.'}</p>
    {!readOnly && capabilities.data?.includes('budget-tax-components-v1') && <BudgetTaxComponents budgetId={budgetId} account={account} revision={revision} readOnly={readOnly} blocked={blocked} reload={reload} onLockChange={setTaxLocked} />}
  </>;
  const value = pricing.data.pricing;
  return <section aria-label="Precio de venta" className="mt-4 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-raised)] p-4 text-sm text-[var(--cx-ink)]">
    <h4 className="font-semibold">Precio de venta con IVA incluido</h4>
    {!coherent && <p role="alert">Los importes corresponden a otra revisión. Actualiza el presupuesto antes de continuar.</p>}
    {coherent && <p className="mt-2 font-semibold">Total a cobrar: <span>{formatMoney(value.gross_total)}</span></p>}
    {coherent && <details className="mt-2">
    <summary className="cursor-pointer text-[var(--cx-muted)]">Ver desglose de costos e IVA</summary>
    <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
      {([['Costo directo', value.direct_cost], ['Gastos generales', value.overhead], ['Utilidad', value.profit], ['Neto', value.net], ['IVA incluido', value.vat]] as const).map(([label, number]) => <div key={label}><dt className="text-[var(--cx-muted)]">{label}</dt><dd className="font-semibold">{formatMoney(number)}</dd></div>)}
    </dl>
    {value.costs_by_category && <div className="mt-3">
      <h5 className="font-semibold">Detalle de costos</h5>
      <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
        {(['Material', 'Mano de obra', 'Ingeniería', 'Equipo', 'Herramienta'] as const).map(category => <div key={category}><dt className="text-[var(--cx-muted)]">{category === 'Material' ? 'Materiales' : category}</dt><dd className="font-semibold">{formatMoney(value.costs_by_category?.[category] ?? '0')}</dd></div>)}
      </dl>
    </div>}
    </details>}
    {!readOnly && !editing && <button type="button" disabled={blocked || !coherent || uncertain || taxLocked} onClick={() => { onLockChange(true); setGross(value.gross_override ?? ''); setOverhead(value.overhead); setEditRevision(revision); setEditing(true); }} className="mt-3 rounded border border-[var(--cx-line)] px-3 py-2 disabled:opacity-50">Editar precio de venta</button>}
    {!readOnly && editing && <div className="mt-3 space-y-2">
      <label className="block">Total a cobrar con IVA incluido <input aria-label="Total a cobrar con IVA incluido" value={gross} onChange={event => setGross(event.target.value)} inputMode="decimal" placeholder="Automático según costos" className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" /></label>
      <label className="block">Gastos generales <input aria-label="Gastos generales" value={overhead} onChange={event => setOverhead(event.target.value)} inputMode="decimal" className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" /></label>
      <p className="text-xs text-[var(--cx-muted)]">Deja el total vacío para calcularlo automáticamente. El servidor calcula el neto, el IVA incluido y la utilidad.</p>
      {editRevision !== revision && <p role="alert">El presupuesto cambió mientras editabas. Cancela y abre el editor nuevamente para revisar los importes.</p>}
      <button type="button" disabled={busy || blocked || uncertain || !coherent || editRevision !== revision || !amount.test(overhead) || (gross !== '' && !amount.test(gross))} onClick={() => { void save(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Guardar precio</button>
      <button type="button" disabled={busy || uncertain} onClick={() => setEditing(false)} className="ml-2 underline">Cancelar</button>
    </div>}
    {uncertain && <div className="mt-3"><p role="alert">Hay un cambio de precio sin confirmar. Revisa el presupuesto antes de volver a guardar.</p><button type="button" disabled={busy} onClick={() => { void review(); }} className="mr-3 underline">Actualizar importes</button><button type="button" disabled={!reviewed || busy} onClick={confirmReview} className="underline">Ya revisé los importes</button>{storageError && <p role="alert">No se pudo registrar la revisión en este dispositivo. El bloqueo permanece activo.</p>}</div>}
    {message && <p role="status" className="mt-2">{message}</p>}
    {capabilities.data?.includes('budget-tax-components-v1') && <BudgetTaxComponents budgetId={budgetId} account={account} revision={revision} readOnly={readOnly} blocked={blocked || busy || editing || uncertain} reload={reload} onLockChange={setTaxLocked} />}
  </section>;
}
