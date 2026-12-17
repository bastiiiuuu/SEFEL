import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { APIError, getApiBaseUrl, getRevision, recordPriceReference } from '../services/api';
import { uncertainFinancialResult } from '../services/financialUncertainty';

const blank = { source: '', product: '', sku: '', url: '', quantity: '', unit: '', price: '' };
export function ReferenceRegistration({ account, resourceId, refresh }: { account: string; resourceId: number; refresh: () => Promise<boolean> }) {
  const marker = `sefel_reference_pending_${encodeURIComponent(getApiBaseUrl())}_${encodeURIComponent(account.toLowerCase())}_${resourceId}`;
  const [revision, setRevision] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const [blocked, setBlocked] = useState(() => { try { return localStorage.getItem(marker) !== null; } catch { return true; } });
  const [reviewed, setReviewed] = useState(false);
  const [message, setMessage] = useState('');
  const [form, setForm] = useState(blank);
  const begin = async () => {
    try { setMessage(''); const current = await getRevision(); if (!Number.isSafeInteger(current) || current < 0) throw new Error(); setRevision(current); }
    catch { setMessage('No se pudo obtener la revisión actual.'); }
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (inFlight.current || revision === null || blocked) return;
    const price = Number(form.price);
    if (!/^\d+$/.test(form.price) || !Number.isSafeInteger(price) || price < 1 || price > 1_000_000_000) {
      setMessage('Ingrese un precio entero entre 1 y 1.000.000.000 CLP.'); return;
    }
    inFlight.current = true; setBusy(true); setMessage('');
    try {
      if (localStorage.getItem(marker) !== null) throw new Error();
      localStorage.setItem(marker, 'pendiente');
      if (localStorage.getItem(marker) !== 'pendiente') throw new Error();
    } catch {
      setBlocked(true); setMessage('No se pudo proteger el registro. No se envió la operación.');
      setBusy(false); inFlight.current = false; return;
    }
    let saved = false;
    try {
      await recordPriceReference([resourceId, form.source, form.product, form.sku, form.url, form.quantity, form.unit, price], revision);
      saved = true;
      setRevision(null); setForm(blank);
      const refreshed = await refresh().catch(() => false);
      if (!refreshed) {
        setBlocked(true); setReviewed(false);
        setMessage('Referencia registrada, pero no se pudo actualizar el historial. Recárguelo antes de registrar otra.');
        return;
      }
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error();
      setMessage('Referencia registrada.');
    } catch (error) {
      if (saved) {
        setBlocked(true); setReviewed(false);
        setMessage('Referencia registrada, pero no se pudo cerrar la protección local. Consulte el historial antes de continuar.');
        return;
      }
      if (error instanceof APIError && !uncertainFinancialResult(error)) {
        try { localStorage.removeItem(marker); if (localStorage.getItem(marker) !== null) throw new Error(); }
        catch { setBlocked(true); setMessage('Revise el historial antes de continuar.'); return; }
        if (error.status === 409) setRevision(null);
        setMessage(error.status === 409 ? 'Los datos cambiaron. Inicie nuevamente el registro.' : error.message);
      } else {
        setBlocked(true); setReviewed(false); setMessage('No se pudo confirmar el resultado. Consulte el historial antes de repetir.');
      }
    } finally { setBusy(false); inFlight.current = false; }
  };
  return <section className="space-y-2 border-t border-[var(--cx-line)] pt-3">
    {blocked ? <div role="alert"><p>{message || 'Hay un registro pendiente de revisión.'}</p>
      <button type="button" disabled={busy} onClick={() => { void refresh().catch(() => false).then(ok => { setReviewed(ok); if (!ok) setMessage('No se pudo actualizar el historial.'); }); }}>Consultar historial nuevamente</button>
      {reviewed && <button type="button" onClick={() => { try { localStorage.removeItem(marker); if (localStorage.getItem(marker) !== null) throw new Error(); setBlocked(false); setRevision(null); setMessage(''); } catch { setMessage('No se pudo cerrar la revisión.'); } }}>Confirmo que revisé el historial</button>}
    </div> : revision === null ? <button type="button" onClick={() => { void begin(); }}>Registrar referencia</button> : <form onSubmit={event => { void submit(event); }} className="grid gap-2 sm:grid-cols-2">
      {([['source','Fuente'],['product','Identificador del producto'],['sku','SKU'],['url','URL de Sodimac'],['quantity','Cantidad de presentación'],['unit','Unidad de presentación'],['price','Precio CLP']] as const).map(([key,label]) => <label key={key}>{label}<input className="block w-full rounded border border-[var(--cx-line)] bg-transparent p-2" type={key === 'url' ? 'url' : 'text'} required value={form[key]} onChange={event => setForm({ ...form, [key]: event.target.value })} /></label>)}
      <button type="submit" disabled={busy}>{busy ? 'Registrando…' : 'Guardar referencia'}</button>
    </form>}
    {!blocked && message && <p role="status">{message}</p>}
  </section>;
}
