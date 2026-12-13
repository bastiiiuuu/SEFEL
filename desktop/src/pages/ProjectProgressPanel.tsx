import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Decimal } from 'decimal.js';
import { addProjectProgress, getApiBaseUrl, getProjectProgress } from '../services/api';
import { useAuth } from '../hooks/useAuth';

export function ProjectProgressPanel({ projectId, readOnly }: { projectId: number; readOnly: boolean }) {
  const account = useAuth().user?.name ?? '';
  const marker = `sefel-progress-uncertain:${getApiBaseUrl()}:${account}:${projectId}`;
  const [selected, setSelected] = useState<number | null>(null);
  const [baseline, setBaseline] = useState<number | null>(null);
  const [value, setValue] = useState('');
  const [observation, setObservation] = useState('');
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(() => localStorage.getItem(marker) === '1');
  const [reviewed, setReviewed] = useState(false);
  const [message, setMessage] = useState('');
  const lock = useRef(false);
  const query = useQuery({ queryKey: ['project-progress', account, projectId], queryFn: () => getProjectProgress(projectId), retry: false });
  const valid = /^\d{1,3}(?:[.,]\d{1,4})?$/.test(value) && new Decimal(value.replace(',', '.')).lte(100);

  async function save() {
    if (lock.current || uncertain || readOnly || selected === null || !valid || observation.length > 1000) return;
    lock.current = true; setBusy(true); setMessage('');
    try {
      const latest = await query.refetch();
      if (latest.isError || !latest.data?.revision) throw new Error('Sin revisión vigente');
      const current = latest.data.progress.lines.find(line => line.line_id === selected);
      if (!current || current.entry_id !== baseline) {
        setMessage('La partida cambió. Revisa su avance y vuelve a seleccionarla antes de guardar.');
        return;
      }
      localStorage.setItem(marker, '1'); setReviewed(false); setUncertain(true);
      await addProjectProgress(projectId, selected, value.replace(',', '.'), observation, latest.data.revision);
      localStorage.removeItem(marker); setUncertain(false); setSelected(null); setValue(''); setObservation('');
      const updated = await query.refetch();
      setMessage(updated.isError ? 'Avance registrado. Actualiza la lista para consultarlo.' : 'Avance registrado.');
    } catch {
      setMessage('No se pudo confirmar el registro. Actualiza y revisa la partida antes de volver a enviar.');
    } finally { lock.current = false; setBusy(false); }
  }

  async function review() {
    setBusy(true); setReviewed(false); setMessage('');
    try {
      const result = await query.refetch();
      if (result.isError) throw result.error;
      setReviewed(true); setMessage('Revisa el avance y la observación antes de confirmar la revisión.');
    } catch { setMessage('No se pudo actualizar el avance.'); }
    finally { setBusy(false); }
  }

  return <section className="space-y-4 py-4" aria-label="Avance físico">
    <h3 className="font-semibold">Avance físico por partida</h3>
    <p className="text-sm text-gray-400">El avance general se pondera por el costo directo histórico de las partidas. Solo se calcula cuando todas tienen un avance informado.</p>
    {query.isLoading && <p>Cargando avance…</p>}
    {query.isError && <p role="alert">No se pudo consultar el avance físico.</p>}
    {query.data && <>
      <p>Avance general: <strong>{query.data.progress.overall === null ? 'Sin información suficiente' : `${query.data.progress.overall.toDecimalPlaces(2, Decimal.ROUND_HALF_UP).toFixed(2).replace('.', ',')} %`}</strong></p>
      {query.data.progress.lines.length === 0 && <p>El proyecto no tiene partidas.</p>}
      <ul className="space-y-2">{query.data.progress.lines.map(line => <li key={line.line_id} className="rounded-lg border border-[var(--cx-line)] p-3">
        <div className="font-medium">{line.code} · {line.name}</div>
        <div className="text-sm">{line.progress === null ? 'Sin avance informado' : `${line.progress.toString().replace('.', ',')} %`}</div>
        {line.observation && <p className="whitespace-pre-wrap break-words text-sm">{line.observation}</p>}
        {!readOnly && <button type="button" disabled={busy || uncertain} onClick={() => { if (selected !== line.line_id) { setValue(''); setObservation(''); } setSelected(line.line_id); setBaseline(line.entry_id); }} className="underline">Registrar avance de {line.name}</button>}
      </li>)}</ul>
    </>}
    {!readOnly && selected !== null && <div className="space-y-2">
      <label htmlFor="project-progress-value" className="block">Avance de la partida (%)</label>
      <input id="project-progress-value" inputMode="decimal" value={value} onChange={event => setValue(event.target.value)} disabled={busy || uncertain} className="w-full rounded-lg border border-[var(--cx-line)] bg-transparent p-2" />
      <label htmlFor="project-progress-observation" className="block">Observación opcional</label>
      <textarea id="project-progress-observation" value={observation} onChange={event => setObservation(event.target.value)} maxLength={1000} disabled={busy || uncertain} className="w-full rounded-lg border border-[var(--cx-line)] bg-transparent p-2" />
      <button type="button" disabled={busy || uncertain || !valid || query.isError} onClick={() => { void save(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Guardar avance</button>
    </div>}
    {uncertain && <><p role="alert">Hay un envío sin confirmar. Actualiza y revisa la partida antes de registrar otro avance.</p><div className="space-x-3"><button type="button" disabled={busy} onClick={() => { void review(); }} className="underline">Actualizar avance</button><button type="button" disabled={busy || !reviewed} onClick={() => { localStorage.removeItem(marker); setUncertain(false); setMessage('Revisión confirmada.'); }} className="underline">Ya revisé la partida</button></div></>}
    {message && <p role="status">{message}</p>}
  </section>;
}
