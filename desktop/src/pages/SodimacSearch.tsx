import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import * as api from '../services/api';
import { formatMoney, formatResourcePrice } from '../utils/money';

export function SodimacSearch({ account, onResource }: { account: string; onResource: (code: string) => void }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [submitted, setSubmitted] = useState('');
  const capabilities = useQuery({ queryKey: ['client-capabilities', account], queryFn: api.getClientCapabilities, enabled: open, retry: false });
  const supported = capabilities.data?.includes('sodimac-manual-v1') === true;
  const results = useQuery({ queryKey: ['sodimac-search', account, submitted], queryFn: () => api.searchSodimacReferences(submitted), enabled: open && supported && submitted.length > 0, retry: false });

  return <><button type="button" className="rounded border border-[var(--cx-line)] px-3 py-2 text-sm text-[var(--cx-ink)]" onClick={() => setOpen(true)}>Buscar referencia Sodimac</button>
    <Modal isOpen={open} onClose={() => { setOpen(false); setSubmitted(''); }} title="Buscar referencia Sodimac">
      <div className="space-y-3 text-sm text-[var(--cx-ink)]">
        <p>Busca un SKU o identificador exacto entre las referencias registradas. La consulta en vivo a Sodimac no está configurada.</p>
        {capabilities.isLoading && <p role="status">Comprobando servidor…</p>}
        {capabilities.isError && <p role="alert">No se pudo comprobar la compatibilidad del servidor. <button type="button" className="underline" onClick={() => { void capabilities.refetch(); }}>Reintentar</button></p>}
        {!capabilities.isLoading && !capabilities.isError && !supported && <p>Esta búsqueda requiere una versión compatible del servidor.</p>}
        {supported && <form onSubmit={(event) => { event.preventDefault(); const value = query.trim(); if (value && value.length <= 60) setSubmitted(value); }} className="flex flex-wrap items-end gap-2">
          <label className="block">SKU o identificador de producto <input value={query} onChange={(event) => { setQuery(event.target.value); setSubmitted(''); }} maxLength={60} className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" /></label>
          <button type="submit" disabled={!query.trim() || results.isFetching} className="rounded bg-red-700 px-3 py-2 text-white disabled:opacity-50">Buscar</button>
        </form>}
        {submitted && results.isLoading && <p role="status">Consultando referencias guardadas…</p>}
        {submitted && results.isError && <p role="alert">No se pudieron consultar las referencias. <button type="button" className="underline" onClick={() => { void results.refetch(); }}>Reintentar</button></p>}
        {submitted && !results.isError && results.data && <>
          {results.data.live_status !== 'not_configured' && <p role="status">Estado de la fuente: {results.data.live_status}</p>}
          {results.data.references.length === 0 && <p>No hay referencias guardadas para este identificador.</p>}
          <ul className="space-y-2">{results.data.references.map((reference) => <li key={reference.id} className="rounded border border-[var(--cx-line)] p-3">
            <p><strong>{reference.resource_name}</strong> · {reference.resource_code} · SKU {reference.sku_id}</p>
            <p>{formatMoney(reference.price_clp)} por {reference.package_quantity} {reference.package_unit} · {formatResourcePrice(reference.normalized_unit_price)} por {reference.target_unit}</p>
            <p>Observado: {reference.observed_at} · Fuente: {reference.source}</p>
            <button type="button" className="underline" onClick={() => { setOpen(false); setSubmitted(''); onResource(reference.resource_code); }}>Ver recurso</button>
          </li>)}</ul>
        </>}
      </div>
    </Modal>
  </>;
}
