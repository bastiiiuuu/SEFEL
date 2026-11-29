import { useEffect, useRef } from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export interface GlassDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void | Promise<void>;
  title: string;
  description: string;
  confirmText?: string;
  cancelText?: string;
  variant?: 'danger' | 'warning' | 'primary' | 'info';
  isLoading?: boolean;
}

export function GlassDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmText = 'Aceptar',
  cancelText = 'Cancelar',
  variant = 'primary',
  isLoading = false,
}: GlassDialogProps) {
  const confirmBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (isOpen) {
      setTimeout(() => confirmBtnRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isOpen) return;
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const variantIcons = {
    danger: <AlertCircle className="h-5 w-5 text-red-500" />,
    warning: <AlertTriangle className="h-5 w-5 text-amber-400" />,
    primary: <CheckCircle2 className="h-5 w-5 text-red-400" />,
    info: <Info className="h-5 w-5 text-blue-400" />,
  };

  const confirmColors = {
    danger: 'bg-red-600 hover:bg-red-500 border-red-500/40 text-white shadow-red-950/40',
    warning: 'bg-amber-600 hover:bg-amber-500 border-amber-500/40 text-white shadow-amber-950/40',
    primary:
      'bg-gradient-to-r from-red-700 to-red-600 hover:from-red-600 hover:to-red-500 border-red-500/40 text-white shadow-red-950/40',
    info: 'bg-blue-600 hover:bg-blue-500 border-blue-500/40 text-white shadow-blue-950/40',
  };

  return (
    <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-150">
      <div
        className="dark:border-white/12 animate-in zoom-in-95 w-full max-w-md rounded-2xl border border-slate-200/80 bg-white/95 p-6 text-slate-800 shadow-2xl backdrop-blur-2xl duration-150 dark:bg-[#191C1F]/95 dark:text-gray-100"
        role="dialog"
        aria-modal="true"
        aria-labelledby="glass-dialog-title"
        aria-describedby="glass-dialog-desc"
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex-shrink-0 rounded-xl border border-slate-200 bg-slate-100 p-2 dark:border-white/10 dark:bg-white/5">
              {variantIcons[variant]}
            </div>
            <h3
              id="glass-dialog-title"
              className="text-base font-bold tracking-wide text-slate-900 dark:text-white"
            >
              {title}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 transition-colors hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-white/10 dark:hover:text-white"
            aria-label="Cerrar diálogo"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p
          id="glass-dialog-desc"
          className="mb-6 pl-1 text-xs leading-relaxed text-gray-600 dark:text-gray-300"
        >
          {description}
        </p>

        <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-3 dark:border-white/10">
          <button
            type="button"
            onClick={onClose}
            disabled={isLoading}
            className="rounded-xl border border-slate-200 bg-slate-100 px-4 py-2 text-xs font-semibold text-gray-600 transition-colors hover:bg-slate-200 hover:text-slate-900 disabled:opacity-50 dark:border-white/10 dark:bg-white/5 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
          >
            {cancelText}
          </button>
          <button
            ref={confirmBtnRef}
            type="button"
            onClick={() => {
              void onConfirm();
            }}
            disabled={isLoading}
            className={`rounded-xl border px-4 py-2 text-xs font-semibold shadow-md transition-all active:scale-[0.98] disabled:opacity-50 ${confirmColors[variant]}`}
          >
            {isLoading ? 'Procesando...' : confirmText}
          </button>
        </div>
      </div>
    </div>
  );
}
