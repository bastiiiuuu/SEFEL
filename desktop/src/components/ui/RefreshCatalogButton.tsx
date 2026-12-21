import { useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { useToast } from '../../hooks/useToast';
import { APIError } from '../../services/api';

function refreshProblem(error: unknown) {
  if (!(error instanceof APIError)) return 'No se pudo actualizar la información. Inténtalo nuevamente.';
  if (error.code === 'CERTIFICATE') return 'No se pudo verificar la conexión segura con el servidor.';
  if (error.status === 0) return 'No se pudo conectar con el servidor. Revisa la conexión.';
  if (error.status === 401) return 'La sesión venció. Inicia sesión nuevamente.';
  if (error.status === 403) return 'Tu cuenta no tiene permiso para consultar esta información.';
  if (error.status === 503) return 'El servicio no está disponible temporalmente. Inténtalo más tarde.';
  if (error.status === 429) return 'Hay demasiadas solicitudes. Espera un momento y vuelve a intentar.';
  return 'El servidor no pudo actualizar la información. Inténtalo nuevamente.';
}

/** Consulta nuevamente los listados visibles sin alterar formularios en edición. */
export function RefreshCatalogButton({ queryKey }: { queryKey: string | readonly string[] }) {
  const client = useQueryClient();
  const toast = useToast();
  const [pending, setPending] = useState(false);

  const refresh = async () => {
    if (pending) return;
    setPending(true);
    try {
      const keys = typeof queryKey === 'string' ? [queryKey] : queryKey;
      await Promise.all(keys.map((key) => client.refetchQueries({ queryKey: [key], type: 'active' }, { throwOnError: true })));
      toast.success('Información actualizada desde el servidor.');
    } catch (error) {
      toast.error(refreshProblem(error));
    } finally {
      setPending(false);
    }
  };

  return <button type="button" onClick={() => void refresh()} disabled={pending}
    className="inline-flex items-center gap-2 rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] px-4 py-2 text-xs font-semibold text-[var(--cx-ink)] hover:bg-[var(--cx-glow)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50">
    <RefreshCw aria-hidden="true" className="h-4 w-4" />{pending ? 'Actualizando…' : 'Actualizar'}
  </button>;
}
