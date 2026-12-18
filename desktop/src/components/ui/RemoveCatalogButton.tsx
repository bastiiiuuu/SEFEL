import { useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { removeCatalogRecord } from '../../services/api';
import { useToast } from '../../hooks/useToast';
import { Modal } from './Modal';

export function RemoveCatalogButton({ catalog, id, name, disabled }: {
  catalog: 'resources' | 'items' | 'apu_catalog'; id: number; name: string; disabled: boolean;
}) {
  const [open, setOpen] = useState(false);
  const running = useRef(false);
  const queryClient = useQueryClient();
  const toast = useToast();
  const mutation = useMutation({ mutationFn: () => removeCatalogRecord(catalog, id) });

  async function remove() {
    if (running.current) return;
    running.current = true;
    try {
      const result = await mutation.mutateAsync();
      toast.success(result.deleted ? 'Registro eliminado.' : 'No se pudieron descartar dependencias; el registro quedó inactivo.');
      setOpen(false);
    } catch (error) {
      toast.error(`${error instanceof Error ? error.message : 'No se pudo confirmar la operación.'} Actualiza el listado antes de reintentar.`);
      setOpen(false);
    } finally {
      for (const key of ['resources', 'items', 'apus', 'item_apus', 'item_cost', 'apu_breakdown', 'apu_cost']) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
      running.current = false;
    }
  }

  return <>
    <button type="button" disabled={disabled} title={`Eliminar ${name}`} aria-label={`Eliminar ${name}`}
      className="rounded-lg p-1 text-gray-500 hover:bg-black/5 dark:text-gray-300 dark:hover:bg-white/10"
      onClick={() => setOpen(true)}><Trash2 className="h-4 w-4" aria-hidden="true" /></button>
    <Modal isOpen={open} onClose={() => { if (!mutation.isPending) setOpen(false); }} title="Eliminar registro"
      description={`El registro ${name} se eliminará si no tiene dependencias; si las tiene o no pueden descartarse, quedará inactivo.`}
      closeOnEscape={!mutation.isPending} closeOnOverlayClick={!mutation.isPending} showCloseButton={!mutation.isPending}>
      <p className="text-sm">Esta operación puede eliminar el registro de forma definitiva.</p>
      <div className="mt-4 flex justify-end gap-2">
        <button type="button" disabled={mutation.isPending} onClick={() => setOpen(false)} className="rounded border px-3 py-2">Cancelar</button>
        <button type="button" disabled={mutation.isPending} onClick={() => { void remove(); }} className="rounded bg-red-700 px-3 py-2 text-white">{mutation.isPending ? 'Procesando…' : 'Confirmar'}</button>
      </div>
    </Modal>
  </>;
}
