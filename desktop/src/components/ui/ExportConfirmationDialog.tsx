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

  if (!isOpen || !result) return null;

  const handleCopySha = () => {
    if (result.sha256) {
      void navigator.clipboard.writeText(result.sha256);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-lg rounded-2xl border border-white/10 bg-slate-900/95 p-6 shadow-2xl backdrop-blur-xl">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
          title="Cerrar"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-3">
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-emerald-400">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-white">{title}</h3>
            <p className="text-xs text-gray-400">
              {result.isNative
                ? 'El archivo ha sido guardado de forma nativa en su equipo.'
                : 'La descarga ha sido iniciada a través de su navegador.'}
            </p>
          </div>
        </div>

        <div className="mt-5 space-y-3 rounded-xl border border-white/5 bg-slate-950/60 p-4 text-xs">
          <div>
            <span className="block font-semibold uppercase tracking-wider text-gray-400 text-[10px]">
              Nombre de Archivo
            </span>
            <span className="mt-0.5 block font-mono font-medium text-white break-all">
              {result.filename}
            </span>
          </div>

          <div>
            <span className="block font-semibold uppercase tracking-wider text-gray-400 text-[10px]">
              Ruta en Disco
            </span>
            <span className="mt-0.5 block font-mono text-gray-300 break-all">
              {result.path}
            </span>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <span className="font-semibold uppercase tracking-wider text-gray-400 text-[10px]">
                Huella Criptográfica (SHA-256)
              </span>
              <button
                onClick={handleCopySha}
                className="flex items-center gap-1 text-[11px] text-gray-400 hover:text-white"
                title="Copiar SHA-256"
              >
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                <span>{copied ? 'Copiado' : 'Copiar'}</span>
              </button>
            </div>
            <div className="mt-1 rounded border border-white/10 bg-slate-900 px-2 py-1.5 font-mono text-[11px] text-red-300 break-all select-all">
              {result.sha256}
            </div>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-white/10 pt-4">
          <div className="flex items-center gap-2">
            {result.isNative && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    void openExportedFile(result.path);
                  }}
                  className="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-white/10 hover:text-white"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-blue-400" />
                  <span>Abrir Archivo</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    void showExportedFileInFolder(result.path);
                  }}
                  className="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-white/10 hover:text-white"
                >
                  <FolderOpen className="h-3.5 w-3.5 text-amber-400" />
                  <span>Mostrar en Carpeta</span>
                </button>
              </>
            )}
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
