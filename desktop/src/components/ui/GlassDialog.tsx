import { useId, useLayoutEffect, useRef } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { fluidMotion, useReducedAppMotion } from '../../theme/motion';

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
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  const reduced = useReducedAppMotion();
  const transition = { duration: reduced ? 0 : fluidMotion.dialog, ease: fluidMotion.ease };
  useLayoutEffect(() => {
    const element = dialog.current;
    if (isOpen && element && !element.open) element.showModal();
    if (!isOpen && reduced && element?.open) element.close();
  }, [isOpen, reduced]);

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
    <dialog
      ref={dialog}
      className="cx-motion-dialog"
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-desc`}
      onClickCapture={(event) => {
        if (!isOpen) {
          event.preventDefault();
          event.stopPropagation();
        }
      }}
      onKeyDownCapture={(event) => {
        if (!isOpen) {
          event.preventDefault();
          event.stopPropagation();
        }
      }}
      onCancel={(event) => {
        event.preventDefault();
        if (isOpen) onClose();
      }}
    >
      <AnimatePresence
        onExitComplete={() => {
          if (!isOpen) dialog.current?.close();
        }}
      >
        {isOpen && (
          <motion.div
            key="backdrop"
            className="cx-motion-backdrop"
            aria-hidden="true"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={transition}
          />
        )}
        {isOpen && (
          <motion.div
            key="panel"
            className="dark:border-white/12 relative m-auto w-full max-w-md rounded-2xl border border-slate-200/80 bg-white/95 p-6 text-slate-800 shadow-2xl backdrop-blur-2xl dark:bg-[#191C1F]/95 dark:text-gray-100"
            initial={reduced ? false : { opacity: 0, scale: 0.98, y: 4 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.98, y: 4 }}
            transition={transition}
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex-shrink-0 rounded-xl border border-slate-200 bg-slate-100 p-2 dark:border-white/10 dark:bg-white/5">
                  {variantIcons[variant]}
                </div>
                <h3
                  id={`${id}-title`}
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
              id={`${id}-desc`}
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
                type="button"
                onClick={() => {
                  void onConfirm();
                }}
                disabled={isLoading}
                className={`rounded-xl border px-4 py-2 text-xs font-semibold shadow-md transition-colors active:scale-[0.98] disabled:opacity-50 ${confirmColors[variant]}`}
              >
                {isLoading ? 'Procesando...' : confirmText}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </dialog>
  );
}
