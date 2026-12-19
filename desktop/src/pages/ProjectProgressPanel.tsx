import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Decimal } from 'decimal.js';
import { addProjectProgress, getApiBaseUrl, getProjectProgress, getProjectProgressHistory, type ProjectProgressEntry } from '../services/api';
import { useAuth } from '../hooks/useAuth';

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Fecha no disponible' : new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'short' }).format(date);
}

export function ProjectProgressPanel({ projectId, readOnly }: { projectId: number; readOnly: boolean }) {
  const account = useAuth().user?.name ?? '';
  const marker = `sefel-progress-uncertain:${getApiBaseUrl()}:${account}:${projectId}`;
  const [selected, setSelected] = useState<number | null>(null);
  const [baseline, setBaseline] = useState<number | null>(null);
  const [baselineRevision, setBaselineRevision] = useState<string | null>(null);
  const [value, setValue] = useState('');
  const [observation, setObservation] = useState('');
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(() => {
    try { return localStorage.getItem(marker) === '1'; }
    catch { return true; }
  });
  const [reviewed, setReviewed] = useState(false);
  const [message, setMessage] = useState('');
  const [showHistory, setShowHistory] = useState(false);
  const [older, setOlder] = useState<ProjectProgressEntry[]>([]);
  const [hasMore, setHasMore] = useState(true);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const lock = useRef(false);
  const query = useQuery({ queryKey: ['project-progress', account, projectId], queryFn: () => getProjectProgress(projectId), retry: false, refetchInterval: 5000, refetchIntervalInBackground: false, refetchOnWindowFocus: 'always', refetchOnReconnect: true });
  const history = useQuery({ queryKey: ['project-progress-history', account, projectId], queryFn: () => getProjectProgressHistory(projectId), enabled: showHistory || uncertain, retry: false, refetchInterval: 5000, refetchIntervalInBackground: false, refetchOnWindowFocus: 'always', refetchOnReconnect: true });
  const historyRows = [...(history.data ?? []), ...older.filter(row => !history.data?.some(item => item.id === row.id))];
  const valid = /^\d{1,3}(?:[.,]\d{1,4})?$/.test(value) && new Decimal(value.replace(',', '.')).lte(100);
  const validObservation = observation.length <= 1000 && [...observation].every(char => {
    const code = char.codePointAt(0) ?? 0;
    return code === 9 || code === 10 || code === 13 || (code >= 32 && (code < 127 || code > 159) && !/^[\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}]$/u.test(char));
  });

  async function save() {
    if (lock.current || uncertain || readOnly || selected === null || !valid || !validObservation) return;
    lock.current = true; setBusy(true); setMessage('');
    let sent = false;
    try {
      const latest = await query.refetch();
      if (latest.isError || !latest.data?.revision) throw new Error('Sin revisión vigente');
      const current = latest.data.progress.lines.find(line => line.line_id === selected);
      if (!current || current.entry_id !== baseline || latest.data.revision !== baselineRevision) {
        setMessage('Los datos cambiaron. Revisa la partida y vuelve a seleccionarla antes de guardar.');
        return;
      }
      localStorage.setItem(marker, '1');
      if (localStorage.getItem(marker) !== '1') throw new Error('No se pudo proteger el envío.');
      setReviewed(false); setUncertain(true); sent = true;
      const entryId = await addProjectProgress(projectId, selected, value.replace(',', '.'), observation, latest.data.revision);
      const updated = await query.refetch();
      if (updated.isError || !updated.data?.revision || !Number.isSafeInteger(entryId) || entryId <= 0 ||
          !updated.data.progress.lines.some(line => line.line_id === selected && line.entry_id === entryId)) throw new Error('No se pudo comprobar el avance.');
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar el marcador.');
      setUncertain(false); setSelected(null); setValue(''); setObservation('');
      if (showHistory) { setOlder([]); setHasMore(true); await history.refetch(); }
      setMessage('Avance registrado.');
    } catch {
      setMessage(sent
        ? 'No se pudo confirmar el registro. Actualiza y revisa la partida antes de volver a enviar.'
        : 'No se envió el avance. Comprueba la conexión y el almacenamiento del dispositivo.');
    } finally { lock.current = false; setBusy(false); }
  }

  async function review() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true); setReviewed(false); setMessage('');
    try {
      const [result, entries] = await Promise.all([query.refetch(), history.refetch()]);
      if (result.isError || !result.data?.revision || entries.isError) throw new Error('No se pudo actualizar el historial.');
      setOlder([]); setHasMore(true); setShowHistory(true);
      setReviewed(true); setMessage('Revisa el historial y la observación antes de confirmar la revisión.');
    } catch { setMessage('No se pudo actualizar el avance.'); }
    finally { lock.current = false; setBusy(false); }
  }

  function confirmReview() {
    try {
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar la revisión.');
      setUncertain(false); setMessage('Revisión confirmada.');
    } catch { setMessage('No se pudo registrar la revisión en este dispositivo. El bloqueo permanece activo.'); }
  }

  async function loadOlder() {
    if (!historyRows.length || loadingOlder) return;
    setLoadingOlder(true);
    try {
      const rows = await getProjectProgressHistory(projectId, historyRows[historyRows.length - 1].id);
      setOlder(previous => [...previous, ...rows]); setHasMore(rows.length === 50);
    } catch { setMessage('No se pudo cargar el historial anterior.'); }
    finally { setLoadingOlder(false); }
  }

  return <section className="space-y-4 py-4" aria-label="Avance físico">
    <h3 className="font-semibold">Avance físico por partida</h3>
    <p className="text-sm text-gray-400">El avance general se pondera por el costo directo histórico de las partidas. Solo se calcula cuando todas tienen un avance informado.</p>
    {query.isLoading && <p>Cargando avance…</p>}
    {query.isError && <p role="alert">No se pudo consultar el avance físico. <button type="button" className="underline" onClick={() => { void query.refetch(); }}>Reintentar avance</button></p>}
    {!query.isError && query.data && <>
      <p>Avance general: <strong>{query.data.progress.overall === null ? 'Sin información suficiente' : `${query.data.progress.overall.toDecimalPlaces(2, Decimal.ROUND_HALF_UP).toFixed(2).replace('.', ',')} %`}</strong></p>
      {query.data.progress.lines.length === 0 && <p>El proyecto no tiene partidas.</p>}
      <ul className="space-y-2">{query.data.progress.lines.map(line => <li key={line.line_id} className="rounded-lg border border-[var(--cx-line)] p-3">
        <div className="font-medium">{line.code} · {line.name}</div>
        <div className="text-sm">{line.progress === null ? 'Sin avance informado' : `${line.progress.toString().replace('.', ',')} %`}</div>
        {line.observation && <p className="whitespace-pre-wrap break-words text-sm">{line.observation}</p>}
        {!readOnly && <button type="button" disabled={busy || uncertain} onClick={() => { if (selected !== line.line_id) { setValue(''); setObservation(''); } setSelected(line.line_id); setBaseline(line.entry_id); setBaselineRevision(query.data?.revision ?? null); }} className="underline">Registrar avance de {line.name}</button>}
      </li>)}</ul>
    </>}
    {!readOnly && selected !== null && <div className="space-y-2">
      <label htmlFor="project-progress-value" className="block">Avance de la partida (%)</label>
      <input id="project-progress-value" inputMode="decimal" value={value} onChange={event => setValue(event.target.value)} disabled={busy || uncertain} className="w-full rounded-lg border border-[var(--cx-line)] bg-transparent p-2" />
      <label htmlFor="project-progress-observation" className="block">Observación opcional</label>
      <textarea id="project-progress-observation" value={observation} onChange={event => setObservation(event.target.value)} maxLength={1000} disabled={busy || uncertain} className="w-full rounded-lg border border-[var(--cx-line)] bg-transparent p-2" />
      {!validObservation && <p role="alert">La observación contiene caracteres no admitidos.</p>}
      <button type="button" disabled={busy || uncertain || !valid || !validObservation || query.isError} onClick={() => { void save(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Guardar avance</button>
    </div>}
    {!uncertain && <button type="button" onClick={() => setShowHistory(value => !value)} aria-expanded={showHistory} className="underline">{showHistory ? 'Ocultar historial' : 'Ver historial de avances'}</button>}
    {(showHistory || uncertain) && <div aria-label="Historial de avances" className="space-y-2">
      {history.isLoading && <p>Cargando historial…</p>}
      {history.isError && <p role="alert">No se pudo consultar el historial de avances. <button type="button" className="underline" onClick={() => { void history.refetch(); }}>Reintentar historial</button></p>}
      {!history.isLoading && !history.isError && historyRows.length === 0 && <p>No hay avances registrados.</p>}
      {!history.isError && <ol className="space-y-2">{historyRows.map(row => <li key={row.id} className="rounded-lg border border-[var(--cx-line)] p-2 text-sm"><span>{row.code} · {row.name}: {row.progress.toString().replace('.', ',')} % · {formatTimestamp(row.created_at)}</span>{row.observation && <p className="whitespace-pre-wrap break-words">{row.observation}</p>}</li>)}</ol>}
      {!history.isError && hasMore && historyRows.length >= 50 && <button type="button" disabled={loadingOlder} onClick={() => { void loadOlder(); }} className="underline">Cargar avances anteriores</button>}
    </div>}
    {uncertain && <><p role="alert">Hay un envío sin confirmar. Actualiza y revisa la partida antes de registrar otro avance.</p><div className="space-x-3"><button type="button" disabled={busy} onClick={() => { void review(); }} className="underline">Actualizar avance</button><button type="button" disabled={busy || !reviewed} onClick={confirmReview} className="underline">Ya revisé la partida</button></div></>}
    {message && <p role="status">{message}</p>}
  </section>;
}
