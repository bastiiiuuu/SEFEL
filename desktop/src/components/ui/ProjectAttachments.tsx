import { useId, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Modal } from './Modal';
import { exportFile } from '../../services/fileExport';
import { listProjectAttachments, uploadProjectAttachment, downloadProjectAttachment, type ProjectAttachment } from '../../services/api';

export function ProjectAttachments({ projectId, expenseId, readOnly = false }: { projectId: number; expenseId?: number; readOnly?: boolean }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [message, setMessage] = useState('');
  const fileId = useId();
  const cameraId = useId();
  const cache = useQueryClient();
  const key = ['project-attachments', projectId, expenseId ?? null];
  const records = useQuery({ queryKey: key, queryFn: () => listProjectAttachments(projectId, expenseId), enabled: open });
  function clearFile() {
    setFile(null);
    if (fileInput.current) fileInput.current.value = '';
    if (cameraInput.current) cameraInput.current.value = '';
  }
  async function upload() {
    if (!file || inFlight.current) return;
    inFlight.current = true; setBusy(true); setMessage('');
    try {
      const latest = await records.refetch();
      if (latest.isError) throw latest.error;
      await uploadProjectAttachment(projectId, file, expenseId);
      clearFile(); setMessage('Archivo guardado.');
      await cache.invalidateQueries({ queryKey: key });
    } catch (error) { setMessage(`${error instanceof Error ? error.message : 'No se pudo confirmar la carga.'} Revise la lista antes de volver a intentarlo.`); await cache.invalidateQueries({ queryKey: key }); }
    finally { inFlight.current = false; setBusy(false); }
  }
  async function download(row: ProjectAttachment) {
    if (inFlight.current) return;
    inFlight.current = true; setBusy(true); setMessage('');
    try {
      const content = await downloadProjectAttachment(projectId, row, expenseId);
      const result = await exportFile(row.file_name, content, row.media_type);
      setMessage(result.cancelled ? 'Descarga cancelada.' : result.isNative ? 'Archivo guardado.' : 'Descarga iniciada.');
    }
    catch (error) { setMessage(error instanceof Error ? error.message : 'No se pudo descargar el archivo.'); }
    finally { inFlight.current = false; setBusy(false); }
  }
  return <>
    <button type="button" className="underline" onClick={() => { setOpen(true); setMessage(''); }}>{expenseId === undefined ? 'Documentos de obra' : 'Comprobantes'}</button>
    <Modal isOpen={open} onClose={() => { if (!busy) { setOpen(false); clearFile(); } }} title={expenseId === undefined ? 'Documentos de obra' : 'Comprobantes del gasto'} closeOnEscape={!busy} closeOnOverlayClick={!busy}>
      <div className="space-y-3 text-sm">
        <p>Archivos PDF, PNG o JPEG de hasta 10 MB.</p>
        {records.isLoading && <p>Cargando archivos…</p>}
        {records.isError && <p role="alert">No se pudo consultar la lista de archivos. <button type="button" className="underline" onClick={() => { void records.refetch(); }}>Reintentar</button></p>}
        {!records.isError && records.data && records.data.length === 0 && <p>No hay archivos registrados.</p>}
        {!records.isError && <ul>{records.data?.map(row => <li key={row.id} className="border-b border-[var(--cx-line)] py-2"><button type="button" disabled={busy} onClick={() => { void download(row); }} className="underline">{row.file_name}</button><span className="ml-2 text-xs">{row.size_bytes} bytes · {row.uploader}</span></li>)}</ul>}
        {!readOnly && <>
          <label htmlFor={fileId} className="block">Seleccionar archivo</label>
          <input ref={fileInput} id={fileId} type="file" accept=".pdf,.png,.jpg,.jpeg" disabled={busy} onChange={event => { if (cameraInput.current) cameraInput.current.value = ''; setFile(event.target.files?.[0] ?? null); }} />
          <label htmlFor={cameraId} className="block">Tomar fotografía</label>
          <input ref={cameraInput} id={cameraId} type="file" accept="image/jpeg,image/png" capture="environment" disabled={busy} onChange={event => { if (fileInput.current) fileInput.current.value = ''; setFile(event.target.files?.[0] ?? null); }} />
          {file && <p>Archivo seleccionado: {file.name}</p>}
          <button type="button" disabled={!file || busy || records.isError} onClick={() => { void upload(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Subir archivo</button>
        </>}
        {message && <p role="status">{message}</p>}
      </div>
    </Modal>
  </>;
}
