import { useRef, useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import * as api from '../services/api';
import type { Contact, Resource } from '../types/api';
import { SodimacCatalog } from './SodimacCatalog';

const initial = { supplier: '', sku: '', source: '', date: '', quantity: '', unit: '', price: '', currency: 'CLP', basis: 'sin_confirmar', terms: '' };
export function SupplierOffers({ resource, suppliers }: { resource: Resource; suppliers: Contact[] }) {
  const account = useAuth().user?.name ?? '';
  const marker = `sefel-offer-uncertain:${api.getApiBaseUrl()}:${account}:${resource.id}`;
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(() => localStorage.getItem(marker) === '1');
  const [reviewed, setReviewed] = useState(false);
  const [message, setMessage] = useState('');
  const [search, setSearch] = useState('');
  const [impact, setImpact] = useState<{ offer: api.SupplierOffer; value: api.SupplierOfferImpact; revision: string } | null>(null);
  const lock = useRef(false);
  const registration = useRef<HTMLDetailsElement>(null);
  const cache = useQueryClient();
  const offers = useQuery({ queryKey: ['supplier-offers', account, resource.id], queryFn: () => api.getSupplierOffers(resource.id), enabled: open, retry: false });
  const history = useQuery({ queryKey: ['supplier-price-changes', account, resource.id], queryFn: () => api.getSupplierPriceChanges(resource.id), enabled: open, retry: false });
  const term = search.trim().toLocaleLowerCase('es');
  const visibleOffers = [...(offers.data?.rows ?? [])]
    .filter(offer => `${offer.supplier_name} ${offer.sku} ${offer.source}`.toLocaleLowerCase('es').includes(term))
    .sort((a, b) => b.observed_on.localeCompare(a.observed_on) || b.id - a.id);
  const field = (key: keyof typeof initial, value: string) => setForm(previous => ({ ...previous, [key]: value }));
  async function refresh() { await Promise.all([offers.refetch(), history.refetch(), cache.invalidateQueries({ queryKey: ['resources'] })]); }
  async function record(event: FormEvent) {
    event.preventDefault(); if (lock.current || uncertain) return; lock.current = true; setBusy(true); setMessage('');
    try {
      const latest = await offers.refetch(); if (latest.isError || !latest.data?.revision) throw new Error('No se pudo obtener la revisión.');
      localStorage.setItem(marker, '1'); setUncertain(true); setReviewed(false);
      await api.recordSupplierOffer([resource.id, Number(form.supplier), form.sku, form.source, form.date, form.quantity, form.unit, form.price, form.currency, form.basis, form.terms], latest.data.revision);
      localStorage.removeItem(marker); setUncertain(false); setForm(initial); await offers.refetch(); setMessage('Oferta registrada como referencia.');
    } catch { setMessage('No se pudo confirmar el registro. Actualiza y revisa antes de enviar nuevamente.'); }
    finally { setBusy(false); lock.current = false; }
  }
  async function inspect(offer: api.SupplierOffer) {
    if (lock.current || uncertain) return; lock.current = true; setBusy(true); setMessage('');
    try { const result = await api.getSupplierOfferImpact(resource.id, offer.id); if (!result.revision) throw new Error(); setImpact({ offer, value: result.impact, revision: result.revision }); }
    catch { setMessage('No se pudo calcular el impacto de la oferta.'); }
    finally { setBusy(false); lock.current = false; }
  }
  async function apply() {
    if (!impact || lock.current || uncertain) return; lock.current = true; setBusy(true); setMessage('');
    try {
      localStorage.setItem(marker, '1'); setUncertain(true); setReviewed(false);
      await api.applySupplierOffer(resource.id, impact.offer.id, resource.unit, String(impact.value.current_master_price), 'Oferta seleccionada por usuario', impact.revision);
      localStorage.removeItem(marker); setUncertain(false); setImpact(null); await refresh(); setMessage('Precio actualizado y registrado en el historial.');
    } catch { setImpact(null); setMessage('No se pudo confirmar el cambio. Actualiza y revisa el precio y su historial antes de intentar nuevamente.'); }
    finally { setBusy(false); lock.current = false; }
  }
  async function review() { setBusy(true); setMessage(''); try { const [a,b] = await Promise.all([offers.refetch(),history.refetch()]); if (a.isError || b.isError) throw new Error(); await cache.invalidateQueries({ queryKey:['resources'] }); setReviewed(true); setMessage('Revisa las ofertas, el historial y el precio actual antes de confirmar la revisión.'); } catch { setMessage('No se pudo actualizar la información.'); } finally { setBusy(false); } }
  async function refreshList() {
    setMessage('');
    setImpact(null);
    const [a, b] = await Promise.all([offers.refetch(), history.refetch()]);
    setMessage(a.isError || b.isError ? 'No se pudo actualizar la lista de ofertas.' : 'Lista de ofertas guardadas actualizada.');
  }
  return <><button type="button" onClick={() => setOpen(true)} className="mr-2 underline">Ofertas</button><Modal isOpen={open} onClose={() => { if (!busy) { setOpen(false); setImpact(null); } }} title={`Ofertas de ${resource.name}`} size="xl" closeOnEscape={!busy} closeOnOverlayClick={!busy}>
    <div className="space-y-5 text-sm">
      <p>Las ofertas son referencias declaradas. Solo se comparan precios con la misma moneda, base y unidad. Los presupuestos emitidos conservan sus valores.</p>
      <p className="text-[var(--cx-muted)]">Actualizar la lista consulta los registros guardados; no consulta precios en vivo a los proveedores.</p>
      <div className="flex flex-wrap gap-2">
        <label>Buscar proveedor o SKU <input value={search} onChange={event => setSearch(event.target.value)} className="ml-2 rounded border border-[var(--cx-line)] bg-transparent px-2 py-1" /></label>
        <button type="button" disabled={busy || offers.isFetching || history.isFetching} onClick={() => { void refreshList(); }} className="rounded border border-[var(--cx-line)] px-3 py-1 disabled:opacity-50">Actualizar lista</button>
        <SodimacCatalog account={account} canRefresh onUse={(_name, price, details) => {
          setForm({ ...initial, sku: details.sku, source: details.url, date: details.observedAt?.slice(0, 10) ?? '', price });
          if (registration.current) registration.current.open = true;
          setMessage('Revisa el proveedor, la presentación y la base del precio antes de registrar la oferta.');
        }} useLabel="como oferta" />
      </div>
      {(offers.isLoading || history.isLoading) && <p role="status">Cargando ofertas e historial…</p>}
      {offers.isError || history.isError ? <p role="alert">No se pudieron consultar ofertas o historial. Verifica la compatibilidad del servidor.</p> : <>
        <ul className="space-y-2">{visibleOffers.map(offer => <li key={offer.id} className="rounded border border-[var(--cx-line)] p-3"><strong>{offer.supplier_name} · {offer.sku}</strong><p>Observada: {offer.observed_on} · {offer.published_price} {offer.currency} / {offer.package_quantity} {offer.package_unit} · base: {offer.price_basis}</p><p>Fuente: {offer.source} · Estado: {offer.status} · Precio por {offer.target_unit}: {offer.normalized_price ?? 'No comparable'}</p><p>Condiciones: {offer.terms?.trim() || 'No declaradas'}</p>{offer.catalog_price && <button type="button" disabled={busy || uncertain} className="underline" onClick={() => { void inspect(offer); }}>Revisar impacto</button>}</li>)}</ul>
        {offers.data?.rows.length === 0 && <p>No hay ofertas registradas.</p>}
        {offers.data && offers.data.rows.length > 0 && visibleOffers.length === 0 && <p>No hay ofertas que coincidan con la búsqueda.</p>}
        <details><summary>Historial de precios</summary><ul>{history.data?.map(row => <li key={row.id}>{row.changed_at} · {row.old_price} {row.old_unit} → {row.new_price} {row.new_unit} · {row.changed_by} · {row.source}</li>)}</ul></details>
      </>}
      {impact && !offers.isError && !history.isError && <section className="rounded border border-red-700 p-3" aria-label="Impacto de la oferta"><h3 className="font-semibold">Confirmar selección</h3><p>Precio actual: {String(impact.value.current_master_price)} · propuesto: {String(impact.value.candidate_unit_price)} · diferencia: {String(impact.value.delta)}</p><p>APU afectados: {impact.value.affected_apus.length} · presupuestos en elaboración relacionados: {impact.value.affected_draft_budgets.length}. Los documentos emitidos no se modifican.</p><p>Base declarada: {impact.offer.price_basis}. Verifica que sea apropiada para tus costos.</p><button type="button" disabled={busy || uncertain} onClick={() => { void apply(); }} className="rounded bg-red-700 px-3 py-2 text-white">Aplicar precio al catálogo</button><button type="button" onClick={() => setImpact(null)} className="ml-3 underline">Cancelar</button></section>}
      <details ref={registration}><summary>Registrar oferta</summary><form onSubmit={event => { void record(event); }} className="grid gap-2 py-3 sm:grid-cols-2"><label>Proveedor<select required value={form.supplier} onChange={event => field('supplier',event.target.value)} className="block w-full rounded border bg-transparent p-2"><option value="">Seleccionar</option>{suppliers.filter(s => s.active).map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>{([['sku','SKU o referencia'],['source','Fuente'],['date','Fecha'],['quantity','Cantidad de presentación'],['unit','Unidad de presentación'],['price','Precio publicado'],['currency','Moneda'],['terms','Condiciones (opcional)']] as const).map(([key,label]) => <label key={key}>{label}<input required={key !== 'terms'} type={key === 'date' ? 'date' : 'text'} value={form[key]} onChange={event => field(key,event.target.value)} className="block w-full rounded border bg-transparent p-2" /></label>)}<label>Base del precio<select value={form.basis} onChange={event => field('basis',event.target.value)} className="block w-full rounded border bg-transparent p-2"><option value="sin_confirmar">Sin confirmar</option><option value="neto">Neto</option><option value="total">Total</option></select></label><button type="submit" disabled={busy || uncertain || offers.isError} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Registrar referencia</button></form></details>
      {uncertain && <div><p role="alert">Hay una operación sin confirmar. Actualiza y revisa antes de volver a enviar.</p><button type="button" disabled={busy} onClick={() => { void review(); }} className="mr-3 underline">Actualizar información</button><button type="button" disabled={!reviewed || busy} onClick={() => { localStorage.removeItem(marker); setUncertain(false); setReviewed(false); }} className="underline">Ya revisé la información</button></div>}
      {message && <p role="status">{message}</p>}
    </div>
  </Modal></>;
}
