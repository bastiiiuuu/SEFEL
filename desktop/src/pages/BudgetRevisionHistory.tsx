import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import { getBudgetRevisionHistory } from '../services/api';

export function BudgetRevisionHistory({ budgetId, onSelect }: { budgetId: number; onSelect: (id: number) => void }) {
  const [open, setOpen] = useState(false);
  const account = useAuth().user?.name ?? '';
  const history = useQuery({ queryKey: ['budget-revision-history', account, budgetId], queryFn: () => getBudgetRevisionHistory(budgetId), enabled: open, retry: false });
  return <><button type="button" onClick={() => setOpen(true)} className="rounded-lg border border-white/20 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/10">Historial de revisiones</button><Modal isOpen={open} onClose={() => setOpen(false)} title="Historial de revisiones">
    <p className="mb-3 text-sm">Cada revisión conserva su relación con el documento anterior.</p>
    {history.isLoading && <p>Cargando historial…</p>}
    {history.isError && <p role="alert">No se pudo consultar el historial. El servidor podría requerir una actualización.</p>}
    {history.data && <ol className="space-y-2">{history.data.map(row => <li key={row.id} className="rounded border border-[var(--cx-line)] p-3 text-sm"><button type="button" className="underline" onClick={() => { setOpen(false); onSelect(row.id); }}>{row.code}</button><span> · {row.date} · {row.status}</span><p>Origen: {row.parent_id === null ? 'Documento inicial' : history.data.find(parent => parent.id === row.parent_id)?.code ?? `ID ${row.parent_id}`}</p>{row.created_by && <p>Creada por {row.created_by} · {row.created_at}</p>}</li>)}</ol>}
  </Modal></>;
}
