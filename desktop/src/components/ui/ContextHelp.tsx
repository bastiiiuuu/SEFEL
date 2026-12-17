import * as Dialog from '@radix-ui/react-dialog';
import { CircleHelp, X } from 'lucide-react';

const topics: Record<string, { title: string; text: string }> = {
  '/dashboard': {
    title: 'Vista general',
    text: 'Consulta los indicadores disponibles para tu perfil. Abre los módulos del menú para revisar el detalle.',
  },
  '/contacts': {
    title: 'Contactos',
    text: 'Registra clientes y proveedores y revisa su estado antes de utilizarlos en nuevos documentos.',
  },
  '/resources': {
    title: 'Recursos',
    text: 'Mantén materiales, mano de obra y equipos con su unidad y precio. Los cambios de catálogo no modifican documentos emitidos.',
  },
  '/apu': {
    title: 'APU',
    text: 'Asocia recursos y cantidades al análisis. Revisa unidad, rendimiento y costo antes de utilizarlo en una partida.',
  },
  '/items': {
    title: 'Partidas',
    text: 'Mantén las partidas y sus unidades. Comprueba el análisis asociado antes de incorporarlas a un presupuesto.',
  },
  '/budgets': {
    title: 'Presupuestos',
    text: 'Selecciona o crea un borrador, agrega partidas y cubicaciones y revisa sus importes. Al emitir se conserva el documento y sus valores históricos.',
  },
  '/projects': {
    title: 'Proyectos',
    text: 'Consulta las obras autorizadas y sus estados. Puedes asociar un presupuesto base y consultar las opciones de seguimiento disponibles para tu perfil.',
  },
  '/reports': {
    title: 'Reportes',
    text: 'Selecciona el reporte y los filtros disponibles; revisa el resultado antes de exportarlo.',
  },
  '/admin': {
    title: 'Administración',
    text: 'Gestiona cuentas, permisos y sesiones según tu perfil. Ante un bloqueo o pérdida de acceso, contacta al propietario.',
  },
  '/settings': {
    title: 'Configuración',
    text: 'Ajusta las preferencias disponibles. El servidor de producción se configura durante la instalación.',
  },
};

export function ContextHelp({ pathname }: { pathname: string }) {
  const topic = topics[pathname] ?? topics['/dashboard'];
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>
        <button type="button" aria-label="Ayuda de esta pantalla" title="Ayuda de esta pantalla">
          <CircleHelp size={18} aria-hidden="true" />
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[100] bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-[101] max-h-[85vh] w-[min(92vw,48rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-slate-300 bg-white p-6 text-slate-900 shadow-xl dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100">
          <div className="flex items-start justify-between gap-4">
            <div>
              <Dialog.Title className="text-lg font-semibold">Ayuda · {topic.title}</Dialog.Title>
              <Dialog.Description className="mt-2 text-sm">{topic.text}</Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button type="button" aria-label="Cerrar ayuda">
                <X size={20} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <h2 className="mt-6 text-base font-semibold">Manual de usuario</h2>
          <p className="mt-1 text-sm">
            Las opciones visibles dependen de tus permisos. Selecciona una sección para consultar su
            orientación.
          </p>
          <div className="mt-3 space-y-2">
            {Object.entries(topics).map(([path, entry]) => (
              <details
                key={path}
                className="rounded border border-slate-300 p-3 text-sm dark:border-slate-600"
              >
                <summary className="cursor-pointer font-medium">{entry.title}</summary>
                <p className="mt-2">{entry.text}</p>
              </details>
            ))}
            <details className="rounded border border-slate-300 p-3 text-sm dark:border-slate-600">
              <summary className="cursor-pointer font-medium">Conexión y acceso</summary>
              <p className="mt-2">
                Si se pierde la conexión, espera a que se restablezca y vuelve a consultar antes de
                repetir una operación. Si no puedes ingresar, solicita asistencia al administrador.
              </p>
            </details>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
