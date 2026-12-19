import { CheckCircle2, Copy, Check, ExternalLink, FolderOpen, X } from 'lucide-react';
import { useState } from 'react';
import type { NativeExportResult } from '../../services/fileExport';
import { openExportedFile, showExportedFileInFolder } from '../../services/fileExport';

interface ExportConfirmationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  result: NativeExportResult | null;
  title?: string;
}

export function ExportConfirmationDialog({
  isOpen,
  onClose,
  result,
  title = 'Archivo Exportado Exitosamente',
}: ExportConfirmationDialogProps) {
  const [copied, setCopied] = useState(false);
  const [actionError, setActionError] = useState('');

  if (!isOpen || !result) return null;

  const handleCopySha = async () => {
    if (result.sha256) {
      setActionError('');
      try {
        await navigator.clipboard.writeText(result.sha256);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      } catch {
        setCopied(false);
        setActionError('No se pudo copiar la huella. Puede seleccionarla y copiarla manualmente.');
      }
    }
  };

  const handleFileAction = async (action: (path: string) => Promise<void>) => {
    setActionError('');
    try {
      await action(result.path);
    } catch {
      setActionError('No se pudo abrir el archivo o su carpeta. Puede acceder desde la ruta indicada.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-lg rounded-2xl border p-6 [border-color:var(--color-border)] [background:var(--color-surface-opaque)] [color:var(--color-text)] shadow-2xl backdrop-blur-xl">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1 text-gray-700 hover:bg-black/5 hover:text-gray-900 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
          title="Cerrar"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-3">
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-emerald-400">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div>
            <h3 className="text-base font-bold [color:var(--color-text)]">{title}</h3>
            <p className="text-xs [color:var(--color-text-secondary)]">
              {result.isNative
                ? 'El archivo ha sido guardado de forma nativa en su equipo.'
                : 'La descarga ha sido iniciada a través de su navegador.'}
            </p>
          </div>
        </div>

        <div className="mt-5 space-y-3 rounded-xl border p-4 [border-color:var(--color-border)] [background:var(--color-bg-secondary)] text-xs">
          <div>
            <span className="block font-semibold uppercase tracking-wider [color:var(--color-text-secondary)] text-[10px]">
              Nombre de Archivo
            </span>
            <span className="mt-0.5 block font-mono font-medium [color:var(--color-text)] break-all">
              {result.filename}
            </span>
          </div>

          <div>
            <span className="block font-semibold uppercase tracking-wider [color:var(--color-text-secondary)] text-[10px]">
              Ruta en Disco
            </span>
            <span className="mt-0.5 block font-mono [color:var(--color-text)] break-all">
              {result.path}
            </span>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <span className="font-semibold uppercase tracking-wider [color:var(--color-text-secondary)] text-[10px]">
                Huella Criptográfica (SHA-256)
              </span>
              <button
                onClick={() => { void handleCopySha(); }}
                aria-label="Copiar SHA-256"
                className="flex items-center gap-1 text-[11px] [color:var(--color-text-secondary)] hover:[color:var(--color-text)]"
                title="Copiar SHA-256"
              >
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                <span>{copied ? 'Copiado' : 'Copiar'}</span>
              </button>
            </div>
            <div className="mt-1 rounded border px-2 py-1.5 font-mono text-[11px] [border-color:var(--color-border)] [background:var(--color-surface-opaque)] [color:var(--color-text)] break-all select-all">
              {result.sha256}
            </div>
          </div>
        </div>

        {actionError && <p role="alert" className="mt-3 text-sm text-red-600 dark:text-red-300">{actionError}</p>}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t pt-4 [border-color:var(--color-border)]">
          <div className="flex items-center gap-2">
            {result.isNative && !result.path.startsWith('content://') && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    void handleFileAction(openExportedFile);
                  }}
                  className="flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors [border-color:var(--color-border)] [background:var(--color-surface-opaque)] [color:var(--color-text)] hover:[background:var(--color-surface-hover)]"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-blue-400" />
                  <span>Abrir Archivo</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    void handleFileAction(showExportedFileInFolder);
                  }}
                  className="flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors [border-color:var(--color-border)] [background:var(--color-surface-opaque)] [color:var(--color-text)] hover:[background:var(--color-surface-hover)]"
                >
                  <FolderOpen className="h-3.5 w-3.5 text-amber-400" />
                  <span>Mostrar en Carpeta</span>
                </button>
              </>
            )}
            {result.path.startsWith('content://') && <span className="text-xs [color:var(--color-text-secondary)]">Abra el documento desde la aplicación Archivos de Android.</span>}
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-1.5 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
          >
            Aceptar
          </button>
        </div>
      </div>
    </div>
  );
}
