import { useState } from 'react';
import type { FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import { getExpiringQuotes } from '../services/api';

/** Consulta explícita: no impone una fecha ni cambia el estado de una cotización. */
export function ExpiringQuotes() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState('');
  const [days, setDays] = useState('');
  const [filter, setFilter] = useState<{ date: string; days: number } | null>(null);
  const quotes = useQuery({ queryKey: ['expiring-quotes', user?.name, filter?.date, filter?.days], queryFn: () => getExpiringQuotes(filter.date, filter.days), enabled: open && filter !== null, retry: false });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const number = Number(days);
    if (!date || !/^\d+$/.test(days) || !Number.isSafeInteger(number) || number > 10000) return;
    if (filter?.date === date && filter.days === number) void quotes.refetch();
    else setFilter({ date, days: number });
  };
  const changed = filter === null || filter.date !== date || !/^\d+$/.test(days) || filter.days !== Number(days);
  return <><button type="button" onClick={() => setOpen(true)} className="rounded-xl border border-[var(--cx-line)] px-4 py-2 text-xs font-semibold">Consultar vencimientos</button>
    <Modal isOpen={open} onClose={() => setOpen(false)} title="Consultar vencimientos">
      <p className="mb-3 text-sm">Seleccione una fecha y margen de consulta. Esta vista no cambia estados ni documentos.</p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label>Fecha de consulta<input type="date" required value={date} onChange={event => setDate(event.target.value)} className="block rounded border border-[var(--cx-line)] bg-transparent p-2" /></label>
        <label>Margen en días<input type="number" min="0" max="10000" step="1" required value={days} onChange={event => setDays(event.target.value)} className="block rounded border border-[var(--cx-line)] bg-transparent p-2" /></label>
        <button type="submit">Consultar</button>
      </form>
      {!changed && quotes.isFetching && <p role="status">Consultando…</p>}
      {!changed && quotes.isError && <p role="alert">No se pudo consultar la vigencia. El servidor podría requerir una actualización.</p>}
      {!changed && !quotes.isError && !quotes.isFetching && quotes.data?.length === 0 && <p>No hay cotizaciones próximas a vencer en el margen indicado.</p>}
      {!changed && !quotes.isError && !quotes.isFetching && quotes.data && <ul className="mt-3 space-y-2">{quotes.data.map(row => <li key={row.id} className="rounded-lg border border-[var(--cx-line)] p-3 text-sm"><strong>{row.code} · {row.project}</strong><p>Cliente: {row.client} · Vence: {row.valid_until} · Días restantes: {row.days_remaining}</p>{row.project_state && <p>Estado de obra: {row.project_state}</p>}</li>)}</ul>}
    </Modal>
  </>;
}
