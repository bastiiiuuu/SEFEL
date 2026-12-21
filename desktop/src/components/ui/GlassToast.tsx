import { CheckCircle2, AlertCircle, AlertTriangle, Info, X } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useToastStore } from '../../hooks/useToast';
import { fluidMotion, useReducedAppMotion } from '../../theme/motion';

export function GlassToastContainer() {
  const { toasts, removeToast } = useToastStore();
  const reduced = useReducedAppMotion();

  const icons = {
    success: <CheckCircle2 className="h-4 w-4 flex-shrink-0 text-emerald-400" />,
    error: <AlertCircle className="h-4 w-4 flex-shrink-0 text-red-400" />,
    warning: <AlertTriangle className="h-4 w-4 flex-shrink-0 text-amber-400" />,
    info: <Info className="h-4 w-4 flex-shrink-0 text-blue-400" />,
  };

  const borders = {
    success: 'border-emerald-500/30 bg-emerald-950/40 text-emerald-200',
    error: 'border-red-500/30 bg-red-950/40 text-red-200',
    warning: 'border-amber-500/30 bg-amber-950/40 text-amber-200',
    info: 'border-blue-500/30 bg-blue-950/40 text-blue-200',
  };

  return (
    <div className="pointer-events-none fixed inset-x-0 top-4 z-[100] mx-auto flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2.5">
      <AnimatePresence initial={false}>
        {toasts.map((toast) => {
          const type = toast.type ?? 'info';
          return (
            <motion.div
              key={toast.id}
              role={type === 'error' ? 'alert' : 'status'}
              initial={reduced ? false : { opacity: 0, y: -12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: reduced ? 0 : -8 }}
              transition={{ duration: reduced ? 0 : fluidMotion.leading, ease: fluidMotion.ease }}
              className={`cx-toast pointer-events-auto flex items-start gap-3 rounded-xl border p-3.5 text-xs shadow-2xl backdrop-blur-xl ${borders[type]}`}
            >
              <div className="mt-0.5">{icons[type]}</div>
              <div className="min-w-0 flex-1">
                {toast.title && <p className="mb-0.5 font-bold text-white">{toast.title}</p>}
                <p className="leading-relaxed opacity-95">{toast.message}</p>
              </div>
              <button
                onClick={() => removeToast(toast.id)}
                className="rounded-md p-1 text-gray-400 transition-colors hover:bg-white/10 hover:text-white"
                aria-label="Cerrar notificación"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
