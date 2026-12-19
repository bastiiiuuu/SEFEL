import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { addProjectLogEntry, getApiBaseUrl, getProjectLog, type ProjectLogEntry } from '../services/api';
import { useAuth } from '../hooks/useAuth';

export function ProjectLogPanel({ projectId, readOnly }: { projectId: number; readOnly: boolean }) {
  const account = useAuth().user?.name ?? '';
  const marker = `sefel-log-uncertain:${getApiBaseUrl()}:${account}:${projectId}`;
  const [text, setText] = useState('');
  const [older, setOlder] = useState<ProjectLogEntry[]>([]);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(() => {
    try { return localStorage.getItem(marker) === '1'; }
    catch { return true; }
  });
  const [message, setMessage] = useState('');
  const lock = useRef(false);
  const entries = useQuery({ queryKey: ['project-log', account, projectId], queryFn: () => getProjectLog(projectId), retry: false });
  const rows = [...(entries.data?.rows ?? []), ...older.filter(row => !entries.data?.rows.some(item => item.id === row.id))];

  async function save() {
    if (lock.current || uncertain || readOnly || !text.trim() || text.length > 1000) return;
    lock.current = true; setBusy(true); setMessage('');
    let sent = false;
    try {
      const latest = await entries.refetch();
      const revision = latest.data?.revision;
      if (latest.isError || !revision) throw new Error('No se pudo obtener la revisión vigente.');
      localStorage.setItem(marker, '1');
      if (localStorage.getItem(marker) !== '1') throw new Error('No se pudo guardar el marcador.');
      setUncertain(true);
      sent = true;
      const entryId = await addProjectLogEntry(projectId, text, revision);
      const refreshed = await entries.refetch();
      if (refreshed.isError || !refreshed.data?.revision || !Number.isSafeInteger(entryId) || entryId <= 0 ||
          !refreshed.data.rows.some((entry) => entry.id === entryId && entry.project_id === projectId)) {
        throw new Error('No se pudo comprobar la observación registrada.');
      }
      localStorage.removeItem(marker);
      if (localStorage.getItem(marker) !== null) throw new Error('No se pudo confirmar el marcador.');
      setUncertain(false); setText(''); setOlder([]); setHasMore(true); setMessage('Observación registrada.');
    } catch {
      setMessage(sent ? 'No se pudo confirmar el registro. Actualiza y revisa la bitácora antes de intentar nuevamente.' : 'No se envió la observación. Comprueba la conexión y el almacenamiento del dispositivo.');
    } finally { lock.current = false; setBusy(false); }
  }

  async function review() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true); setMessage('');
    try {
      const result = await entries.refetch();
      if (result.isError || !result.data?.revision) throw new Error('No se pudo obtener la revisión vigente.');
      setOlder([]); setHasMore(true);
      setMessage('Revisa si la observación aparece en la lista. Después confirma la revisión para permitir otro envío.');
    } catch { setMessage('No se pudo actualizar la bitácora.'); }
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
    if (!rows.length || loadingOlder) return;
    setLoadingOlder(true);
    try { const result = await getProjectLog(projectId, rows[rows.length - 1].id); setOlder(previous => [...previous, ...result.rows]); setHasMore(result.rows.length === 50); }
    catch { setMessage('No se pudieron cargar observaciones anteriores.'); }
    finally { setLoadingOlder(false); }
  }

  return <section className="space-y-4 py-4" aria-label="Bitácora de obra">
    <h3 className="font-semibold">Bitácora de obra</h3>
    <p className="text-sm text-gray-400">Las observaciones registradas conservan su autor y no se pueden modificar.</p>
    {entries.isLoading && <p>Cargando bitácora…</p>}
    {entries.isError ? <p role="alert">No se pudo consultar la bitácora. <button type="button" className="underline" onClick={() => { void entries.refetch(); }}>Reintentar</button></p> : <>
      {rows.length === 0 && !entries.isLoading && <p>No hay observaciones registradas.</p>}
      <ol className="space-y-3">{rows.map(row => <li key={row.id} className="rounded-lg border border-[var(--cx-line)] p-3"><div className="text-xs text-gray-400">{row.author} · {row.created_at}</div><p className="mt-1 whitespace-pre-wrap break-words">{row.body}</p></li>)}</ol>
      {hasMore && rows.length >= 50 && <button type="button" disabled={loadingOlder} onClick={() => { void loadOlder(); }} className="underline">Cargar anteriores</button>}
    </>}
    {!readOnly && <div className="space-y-2"><label htmlFor="project-log-text" className="block">Nueva observación</label><textarea id="project-log-text" value={text} onChange={event => setText(event.target.value)} maxLength={1000} disabled={busy || uncertain} className="w-full rounded-lg border border-[var(--cx-line)] bg-transparent p-2" rows={3} /><p className="text-xs text-gray-400">{text.length}/1000</p><button type="button" disabled={busy || uncertain || entries.isError || !text.trim()} onClick={() => { void save(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Registrar observación</button></div>}
    {uncertain && <p role="alert">Hay un envío sin confirmar. Actualiza y revisa la bitácora antes de registrar otra observación.</p>}
    {uncertain && <div className="space-x-3"><button type="button" disabled={busy} onClick={() => { void review(); }} className="underline">Actualizar bitácora</button><button type="button" disabled={busy || !message.startsWith('Revisa si')} onClick={confirmReview} className="underline">Ya revisé la lista</button></div>}
    {message && <p role="status">{message}</p>}
  </section>;
}
