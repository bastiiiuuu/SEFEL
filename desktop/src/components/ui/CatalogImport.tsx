import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Modal } from './Modal';
import { exportFile } from '../../services/fileExport';
import { catalogTemplate, previewCatalogImport, confirmCatalogImport, type ImportCatalog, type ImportFormat, type ImportPreview } from '../../services/api';

export function CatalogImport({ catalog }: { catalog: ImportCatalog }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [inputVersion, setInputVersion] = useState(0);
  const [format, setFormat] = useState<ImportFormat>('csv');
  const [file, setFile] = useState<File | null>(null);
  const [prepared, setPrepared] = useState<{ content: ArrayBuffer; preview: ImportPreview; revision: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  async function download() {
    setBusy(true); setMessage('');
    try {
      const content = await catalogTemplate(catalog, format);
      await exportFile(`plantilla-${catalog}.${format}`, content, format === 'csv' ? 'text/csv' : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'No se pudo descargar la plantilla.'); }
    finally { setBusy(false); }
  }
  async function preview() {
    if (!file || busy) return;
    setBusy(true); setPrepared(null); setMessage('');
    try {
      if (file.size < 1 || file.size > 1_048_576) throw new Error('El archivo debe tener contenido y pesar como máximo 1 MiB.');
      if (!file.name.toLowerCase().endsWith(`.${format}`)) throw new Error('La extensión debe coincidir con el formato seleccionado.');
      const content = await file.arrayBuffer();
      const result = await previewCatalogImport(catalog, format, content);
      if (!result.revision) throw new Error('El servidor no devolvió la revisión necesaria.');
      setPrepared({ content, preview: result.preview, revision: result.revision });
    } catch (error) { setMessage(error instanceof Error ? error.message : 'No se pudo revisar el archivo.'); }
    finally { setBusy(false); }
  }
  async function confirm() {
    if (!prepared || busy || prepared.preview.errors.length) return;
    setBusy(true); setMessage('');
    try {
      const result = await confirmCatalogImport(catalog, format, prepared.content, prepared.preview.sha256, prepared.revision);
      if (result.errors.length) { setPrepared({ ...prepared, preview: { ...prepared.preview, errors: result.errors } }); setMessage('El lote presenta errores. Vuelva a revisar el archivo.'); return; }
      setMessage(`Importación terminada: ${result.created.length} registros creados.`);
      setPrepared(null); setFile(null); setInputVersion(value => value + 1);
      await queryClient.invalidateQueries();
    } catch (error) {
      setPrepared(null);
      setMessage(`${error instanceof Error ? error.message : 'No se pudo confirmar la importación.'} Revise el catálogo antes de volver a intentarlo.`);
      await queryClient.invalidateQueries();
    } finally { setBusy(false); }
  }
  return <>
    <button type="button" onClick={() => { setOpen(true); setMessage(''); }} className="rounded-xl border border-[var(--cx-line)] px-4 py-2 text-xs font-semibold text-[var(--cx-ink)]">Importar catálogo</button>
    <Modal isOpen={open} onClose={() => { if (!busy) { setOpen(false); setPrepared(null); setFile(null); setInputVersion(value => value + 1); } }} title="Importar catálogo" closeOnEscape={!busy} closeOnOverlayClick={!busy}>
      <div className="space-y-4 text-sm">
        <p>Importe primero recursos, después APU y finalmente partidas. Máximo 1 MiB y 500 filas.</p>
        <label className="block" htmlFor="import-format">Formato</label>
        <select id="import-format" value={format} disabled={busy} onChange={event => { setFormat(event.target.value as ImportFormat); setFile(null); setPrepared(null); }} className="rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2 text-[var(--cx-ink)]"><option value="csv">CSV</option><option value="xlsx">Excel XLSX</option></select>
        <button type="button" disabled={busy} onClick={() => { void download(); }} className="ml-3 underline">Descargar plantilla</button>
        <label className="block" htmlFor="catalog-file">Archivo</label>
        <input id="catalog-file" key={`${format}-${inputVersion}`} type="file" accept={format === 'csv' ? '.csv' : '.xlsx'} disabled={busy} onChange={event => { setFile(event.target.files?.[0] ?? null); setPrepared(null); setMessage(''); }} />
        <div><button type="button" disabled={!file || busy} onClick={() => { void preview(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Revisar archivo</button></div>
        {prepared && <div aria-live="polite">
          <p>{(prepared.preview.rows ?? prepared.preview.groups ?? []).length} registros o grupos revisados; {prepared.preview.errors.length} errores.</p>
          {(prepared.preview.rows ?? prepared.preview.groups ?? []).length > 0 && <ul className="max-h-48 overflow-auto rounded border border-[var(--cx-line)] p-2">{(prepared.preview.rows ?? prepared.preview.groups ?? []).map((entry, index) => {
            const item = entry as { row?: number; name?: string; category?: string; unit?: string; price?: unknown; links?: { code?: string; name?: string; quantity?: string }[] };
            return <li key={`${item.row}-${index}`} className="border-b border-[var(--cx-line)] py-1"><span>Fila {item.row}: {item.name} · {item.category ? `${item.category} · ` : ''}{item.unit}{item.price != null ? ` · ${String(item.price)}` : ''}</span>{item.links && <ul className="pl-4">{item.links.map((link, linkIndex) => <li key={`${link.code}-${linkIndex}`}>{link.code} · {link.name} · {link.quantity}</li>)}</ul>}</li>;
          })}</ul>}
          {prepared.preview.errors.length > 0 && <ul className="max-h-40 overflow-auto">{prepared.preview.errors.map((error, index) => <li key={`${error.row}-${index}`}>Fila {error.row}: {error.message}</li>)}</ul>}
        </div>}
        {message && <p role="status">{message}</p>}
        <button type="button" disabled={!prepared || prepared.preview.errors.length > 0 || busy} onClick={() => { void confirm(); }} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Confirmar importación</button>
      </div>
    </Modal>
  </>;
}
