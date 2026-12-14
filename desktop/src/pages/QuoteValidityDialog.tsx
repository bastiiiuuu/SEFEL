import { useState } from 'react';
import type { FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import { getQuoteValidity } from '../services/api';

const labels = { programada: 'Programada', vigente: 'Vigente', vence_pronto: 'Próxima a vencer', vencida: 'Vencida' };
export function QuoteValidityDialog({ budgetId }: { budgetId: number }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState('');
  const [days, setDays] = useState('');
  const [filter, setFilter] = useState<{ date: string; days: number } | null>(null);
  const validity = useQuery({ queryKey: ['quote-validity', user?.name, budgetId, filter?.date, filter?.days], queryFn: () => getQuoteValidity(budgetId, filter.date, filter.days), enabled: open && filter !== null, retry: false });
  const submit = (event: FormEvent) => {
    event.preventDefault(); const number = Number(days);
    if (!date || !/^\d+$/.test(days) || !Number.isSafeInteger(number) || number > 10000) return;
    if (filter?.date === date && filter.days === number) void validity.refetch(); else setFilter({ date, days: number });
  };
  const changed = filter === null || filter.date !== date || !/^\d+$/.test(days) || filter.days !== Number(days);
  return <><button type="button" onClick={() => setOpen(true)} className="rounded-lg border border-[var(--cx-line)] px-3 py-1.5 text-xs font-semibold">Consultar vigencia</button>
    <Modal isOpen={open} onClose={() => setOpen(false)} title="Consultar vigencia">
      <p className="mb-3 text-sm">Indique fecha y margen para consultar. El documento emitido no se modifica.</p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label>Fecha de consulta<input type="date" required value={date} onChange={event => setDate(event.target.value)} className="block rounded border border-[var(--cx-line)] bg-transparent p-2" /></label>
        <label>Margen en días<input type="number" min="0" max="10000" step="1" required value={days} onChange={event => setDays(event.target.value)} className="block rounded border border-[var(--cx-line)] bg-transparent p-2" /></label>
        <button type="submit">Consultar</button>
      </form>
      {!changed && validity.isFetching && <p role="status">Consultando…</p>}
      {!changed && validity.isError && <p role="alert">No se pudo consultar la vigencia. El servidor podría requerir una actualización.</p>}
      {!changed && !validity.isError && !validity.isFetching && validity.data && (validity.data.status === 'sin_vigencia_registrada' ? <p>Este documento no tiene vigencia registrada.</p> : <div className="mt-3 rounded-lg border border-[var(--cx-line)] p-3 text-sm"><strong>{labels[validity.data.status]}</strong><p>Desde: {validity.data.valid_from} · Hasta: {validity.data.valid_until} · Días restantes: {validity.data.days_remaining}</p></div>)}
    </Modal>
  </>;
}
