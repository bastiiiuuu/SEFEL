import { useEffect, useRef, useState } from 'react';
import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
import { Modal } from '../components/ui/Modal';
import { getDocumentBytes } from '../services/api';

export default function BudgetPdfPreview({ budgetId, onClose }: { budgetId: number; onClose: () => void }) {
  const [document, setDocument] = useState<PDFDocumentProxy | null>(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [rendering, setRendering] = useState(false);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let cancelled = false;
    let task: PDFDocumentLoadingTask | undefined;
    void (async () => {
      try {
        const bytes = await getDocumentBytes(budgetId);
        const [pdf, worker] = await Promise.all([import('pdfjs-dist'), import('pdfjs-dist/build/pdf.worker.min.mjs?url')]);
        if (cancelled) return;
        pdf.GlobalWorkerOptions.workerSrc = worker.default;
        task = pdf.getDocument({ data: bytes, enableXfa: false });
        const loaded = await task.promise;
        if (!cancelled) setDocument(loaded);
      } catch {
        if (!cancelled) setError('No se pudo abrir el PDF. Compruebe la conexión o descargue el documento.');
      }
    })();
    return () => { cancelled = true; if (task) void task.destroy(); };
  }, [budgetId, attempt]);

  useEffect(() => {
    if (!document || !canvas.current) return;
    let cancelled = false;
    let renderTask: RenderTask | undefined;
    setRendering(true);
    setError('');
    void (async () => {
      try {
        const pdfPage = await document.getPage(page);
        if (cancelled || !canvas.current) return;
        const element = canvas.current;
        const natural = pdfPage.getViewport({ scale: 1 });
        const width = Math.max(200, Math.min(element.parentElement?.clientWidth ?? 700, 1000));
        const viewport = pdfPage.getViewport({ scale: width / natural.width });
        const density = Math.min(window.devicePixelRatio || 1, 2);
        element.width = Math.ceil(viewport.width * density);
        element.height = Math.ceil(viewport.height * density);
        element.style.width = `${viewport.width}px`;
        element.style.maxWidth = '100%';
        element.style.height = 'auto';
        const context = element.getContext('2d');
        if (!context) throw new Error('canvas unavailable');
        renderTask = pdfPage.render({ canvas: element, canvasContext: context, viewport, transform: density === 1 ? undefined : [density, 0, 0, density, 0, 0] });
        await renderTask.promise;
      } catch {
        if (!cancelled) setError('No se pudo mostrar esta página. Puede descargar el PDF.');
      } finally {
        if (!cancelled) setRendering(false);
      }
    })();
    return () => { cancelled = true; renderTask?.cancel(); };
  }, [document, page]);

  return <Modal isOpen onClose={onClose} title="Vista previa del PDF" size="full">
    {!document && !error && <p role="status">Cargando documento…</p>}
    {error && <div role="alert" className="space-y-2 text-red-600 dark:text-red-300"><p>{error}</p>{!document && <button type="button" onClick={() => { setError(''); setAttempt((value) => value + 1); }} className="rounded border px-3 py-2">Reintentar</button>}</div>}
    {document && <>
      <div className="mb-3 flex items-center justify-center gap-4">
        <button type="button" disabled={page <= 1 || rendering} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2 disabled:opacity-50">Anterior</button>
        <span aria-live="polite">Página {page} de {document.numPages}</span>
        <button type="button" disabled={page >= document.numPages || rendering} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2 disabled:opacity-50">Siguiente</button>
      </div>
      {rendering && <p role="status">Cargando página…</p>}
      <div className="flex justify-center overflow-auto bg-white"><canvas ref={canvas} aria-label={`Página ${page} del PDF`} /></div>
    </>}
  </Modal>;
}
