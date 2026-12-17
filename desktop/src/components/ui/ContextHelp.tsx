import * as Dialog from '@radix-ui/react-dialog';
import { CircleHelp, X } from 'lucide-react';

const topics: Record<string, { title: string; text: string }> = {
  '/login': {
    title: 'Ingreso',
    text: 'Ingresa con tu cuenta autorizada. Si no puedes acceder, solicita asistencia al administrador.',
  },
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

const instructions: Record<string, string[]> = {
  '/login': [
    'Ingresa tu usuario y contraseña; si corresponde, escribe también tu código de autenticación.',
    'Si necesitas una cuenta, selecciona Solicitar acceso y espera la revisión de un administrador.',
    'Para recuperar el acceso, solicita un código al administrador y utiliza Restablecer contraseña para introducirlo.',
  ],
  '/dashboard': [
    'Revisa los indicadores y abre el módulo correspondiente para consultar sus registros.',
  ],
  '/contacts': [
    'Abre Contactos y selecciona el tipo de registro.',
    'Completa los datos solicitados y guarda. Para cambiar un registro, selecciónalo y revisa sus datos antes de guardar.',
    'Comprueba si el contacto está activo antes de seleccionarlo para un nuevo documento.',
  ],
  '/resources': [
    'En Recursos, selecciona Nuevo Recurso y completa nombre, categoría, unidad y precio.',
    'Guarda y verifica el registro en la lista. Para modificarlo, selecciónalo y usa la opción de edición.',
  ],
  '/apu': [
    'Abre un análisis y selecciona los recursos que lo componen.',
    'Indica cantidades y revisa el costo calculado antes de usar el análisis.',
  ],
  '/items': [
    'En Partidas, crea o selecciona una partida y verifica su unidad.',
    'Revisa sus componentes y costo antes de agregarla a un presupuesto.',
  ],
  '/budgets': [
    'Selecciona Nuevo Presupuesto, completa los datos y guarda el borrador.',
    'Abre el borrador, agrega partidas y cantidades, y comprueba el total.',
    'Para modificar datos de un borrador existente, selecciónalo y utiliza la opción Editar. Si la información cambió en otra sesión, recarga antes de guardar.',
    'Cuando esté listo, emítelo y revisa el documento. Registra el envío al cliente para continuar con el proyecto. Un documento emitido conserva sus valores.',
  ],
  '/projects': [
    'Abre Proyectos y selecciona una obra de la lista; también puedes crear un proyecto si tu perfil lo permite.',
    'Consulta o asigna el presupuesto base y revisa el estado de la obra. Los presupuestos adicionales asociados no modifican el cálculo de la base.',
    'En los paneles disponibles, registra y revisa asignaciones, gastos, compromisos, bitácora o avance según tus permisos.',
    'Si una respuesta no confirma un gasto o compromiso, consulta los movimientos antes de repetir la operación.',
  ],
  '/reports': [
    'Abre Reportes, elige el informe y ajusta los filtros disponibles.',
    'Comprueba el resultado antes de exportarlo.',
  ],
  '/admin': [
    'En Administración revisa las cuentas y solicitudes que tu perfil puede gestionar.',
    'Comprueba la identidad y los permisos antes de autorizar una cuenta o cambiar su acceso.',
  ],
  '/settings': [
    'Abre Configuración y ajusta las preferencias disponibles.',
    'Comprueba la apariencia seleccionada en los módulos que utilizas.',
  ],
};

const profiles = [
  {
    title: 'Propietario',
    text: 'La cuenta propietaria aparece como Administrador principal. Administra la instalación y las cuentas autorizadas y puede acceder a las funciones comerciales.',
  },
  {
    title: 'Administrador técnico',
    text: 'El perfil Administrador gestiona las opciones de administración y seguridad autorizadas. No dispone de acceso comercial por defecto.',
  },
  {
    title: 'Cargo Mayor',
    text: 'Trabaja con catálogos, presupuestos y proyectos según sus permisos; revisa los movimientos pendientes antes de aprobarlos.',
  },
  {
    title: 'Jefe de Terreno',
    text: 'Consulta los proyectos asignados y registra la información de obra autorizada. Los gastos que registre quedan pendientes de revisión.',
  },
];

export function ContextHelp({ pathname }: { pathname: string }) {
  const currentPath = topics[pathname] ? pathname : '/dashboard';
  const topic = topics[currentPath];
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>
        <button
          type="button"
          aria-label="Ayuda de esta pantalla"
          title="Ayuda de esta pantalla"
          className="rounded-lg p-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-600"
        >
          <CircleHelp size={18} aria-hidden="true" />
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[100] bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-[101] max-h-[85vh] w-[min(92vw,48rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-[var(--cx-line)] bg-[var(--color-surface-opaque)] p-6 text-[var(--cx-ink)] shadow-xl">
          <div className="flex items-start justify-between gap-4">
            <div>
              <Dialog.Title className="text-lg font-semibold">Ayuda · {topic.title}</Dialog.Title>
              <Dialog.Description className="mt-2 text-sm">{topic.text}</Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Cerrar ayuda"
                className="rounded-lg p-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-600"
              >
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
            <details open className="rounded border border-[var(--cx-line)] p-3 text-sm">
              <summary className="cursor-pointer font-medium">Pasos de esta pantalla</summary>
              <ol className="mt-2 list-decimal space-y-1 pl-5">
                {instructions[currentPath].map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </details>
            {Object.entries(topics).map(([path, entry]) => (
              <details
                key={path}
                className="rounded border border-slate-300 p-3 text-sm dark:border-slate-600"
              >
                <summary className="cursor-pointer font-medium">{entry.title}</summary>
                <p className="mt-2">{entry.text}</p>
                <ol className="mt-2 list-decimal space-y-1 pl-5">
                  {instructions[path].map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              </details>
            ))}
            {profiles.map((profile) => (
              <details
                key={profile.title}
                className="rounded border border-slate-300 p-3 text-sm dark:border-slate-600"
              >
                <summary className="cursor-pointer font-medium">Perfil: {profile.title}</summary>
                <p className="mt-2">{profile.text}</p>
              </details>
            ))}
            <details className="rounded border border-slate-300 p-3 text-sm dark:border-slate-600">
              <summary className="cursor-pointer font-medium">Conexión y acceso</summary>
              <p className="mt-2">
                Si se pierde la conexión, espera a que se restablezca y vuelve a consultar antes de
                repetir una operación. Si un guardado no se confirma, revisa su resultado antes de
                intentarlo otra vez. Si no puedes ingresar, solicita asistencia al administrador.
              </p>
            </details>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
