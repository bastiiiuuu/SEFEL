import { useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import * as api from '../../services/api';
import { useToast } from '../../hooks/useToast';
import type { Budget } from '../../types/api';
import { Modal } from './Modal';

export function DeleteDraftBudgetButton({ id, code }: { id: number; code: string }) {
  const [preview, setPreview] = useState<{ budget: Budget; revision: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  const queryClient = useQueryClient();
  const toast = useToast();

  async function open() {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      const data = await api.getDraftDeletionPreview(id);
      if (data.budget.status !== 'En elaboración') throw new Error('El presupuesto ya no es un borrador.');
      setPreview(data);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo revisar el presupuesto.');
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
    } finally { running.current = false; setBusy(false); }
  }

  async function remove() {
    if (!preview || running.current) return;
    running.current = true;
    setBusy(true);
    try {
      await api.deleteDraftBudget(id, preview.revision);
      toast.success('Borrador eliminado.');
    } catch (error) {
      toast.error(`${error instanceof Error ? error.message : 'No se pudo confirmar la operación.'} Actualiza la lista antes de reintentar.`);
    } finally {
      setPreview(null);
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
      running.current = false;
      setBusy(false);
    }
  }

  return <>
    <button type="button" aria-label={`Eliminar borrador ${code}`} title={`Eliminar borrador ${code}`} disabled={busy}
      className="rounded-lg p-1 text-gray-500 hover:bg-black/5 dark:text-gray-300 dark:hover:bg-white/10"
      onClick={() => { void open(); }}><Trash2 className="h-4 w-4" aria-hidden="true" /></button>
    <Modal isOpen={preview !== null} onClose={() => { if (!busy) setPreview(null); }} title="Eliminar borrador"
      description={preview ? `${preview.budget.code} · ${preview.budget.project}` : undefined}
      closeOnEscape={!busy} closeOnOverlayClick={!busy} showCloseButton={!busy}>
      <p className="text-sm">Se eliminará definitivamente si no tiene partidas ni otras dependencias. Los emitidos se conservan.</p>
      <div className="mt-4 flex justify-end gap-2">
        <button type="button" disabled={busy} onClick={() => setPreview(null)} className="rounded border px-3 py-2">Cancelar</button>
        <button type="button" disabled={busy} onClick={() => { void remove(); }} className="rounded bg-red-700 px-3 py-2 text-white">{busy ? 'Procesando…' : 'Confirmar'}</button>
      </div>
    </Modal>
  </>;
}
