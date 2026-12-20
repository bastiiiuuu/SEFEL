import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Modal } from '../components/ui/Modal';
import * as api from '../services/api';
import { formatMoney } from '../utils/money';
import { SodimacIndex } from './SodimacIndex';

export function SodimacCatalog({ account, canRefresh, onUse, useLabel = 'en nuevo recurso' }: { account: string; canRefresh: boolean; onUse?: (name: string, price: string, details: { url: string; sku: string; observedAt: string | null }) => void; useLabel?: string }) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const client = useQueryClient();
  const capabilities = useQuery({ queryKey: ['client-capabilities', account], queryFn: api.getClientCapabilities, enabled: open, retry: false });
  const supported = capabilities.data?.includes('sodimac-public-catalog-v1') === true;
  const indexed = capabilities.data?.includes('sodimac-public-catalog-v2') === true;
  const key = ['sodimac-catalog', account];
  const catalog = useQuery({ queryKey: key, queryFn: api.getSodimacCatalog, enabled: open && supported && !indexed, retry: false,
    refetchInterval: query => query.state.data?.status === 'updating' ? 3000 : false });
  const update = useMutation({ mutationFn: api.refreshSodimacCatalog, onSuccess: () => { void client.invalidateQueries({ queryKey: key }); } });
  const updating = update.isPending || catalog.data?.status === 'updating';
  const rows = (catalog.data?.products ?? []).filter(item => `${item.name} ${item.sku_id ?? ''} ${item.product_id ?? ''}`.toLocaleLowerCase('es').includes(search.trim().toLocaleLowerCase('es')));
  const currentPage = Math.min(page, Math.max(0, Math.ceil(rows.length / 50) - 1));
  return <><button type="button" className="rounded-xl border border-[var(--cx-line)] px-3 py-2 text-sm" onClick={() => setOpen(true)}>Productos Sodimac</button>
    <Modal isOpen={open} onClose={() => setOpen(false)} title="Productos Sodimac">
      <div className="space-y-4 text-sm text-[var(--cx-ink)]">
        {capabilities.isPending && <p role="status">Comprobando disponibilidad…</p>}
        {capabilities.isError && <p role="alert">No se pudo comprobar el servidor. <button type="button" className="underline" onClick={() => { void capabilities.refetch(); }}>Reintentar</button></p>}
        {capabilities.data && !supported && !indexed && <p>El catálogo estará disponible al actualizar el servidor.</p>}
        {indexed && <SodimacIndex account={account} canRefresh={canRefresh} onUse={onUse ? (name, price, details) => { setOpen(false); onUse(name, price, details); } : undefined} useLabel={useLabel} />}
        {supported && !indexed && <>
          <p className="text-[var(--cx-muted)]">Materiales, ferretería, herramientas e instalaciones. Los precios son de referencia y no modifican tus recursos.</p>
          {canRefresh && <button type="button" disabled={updating} onClick={() => update.mutate()} className="rounded-lg bg-red-700 px-4 py-2 text-white disabled:opacity-50">{updating ? 'Actualizando…' : 'Actualizar productos'}</button>}
          {updating && <p role="status">La actualización continúa en segundo plano.</p>}
          {(update.isError || catalog.data?.status === 'failed') && <p role="alert">No se pudo actualizar. El catálogo guardado se conserva.</p>}
          {catalog.isError && <p role="alert">No se pudo leer el catálogo. <button type="button" className="underline" onClick={() => { void catalog.refetch(); }}>Reintentar</button></p>}
          {catalog.isPending && <p role="status">Cargando productos…</p>}
          {catalog.data && <>
            <p>Última actualización: {catalog.data.observed_at ? new Date(catalog.data.observed_at).toLocaleString('es-CL') : 'Aún no se ha actualizado'}</p>
            {(catalog.data.coverage === 'primera_pagina' || catalog.data.coverage === 'muestra_parcial') && <p className="text-[var(--cx-muted)]">Muestra parcial de las categorías consultadas.</p>}
            <label className="block">Buscar producto <input value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" placeholder="Ej.: cemento, clavos o SKU" /></label>
            <p>{rows.length} productos encontrados</p>
            <ul className="max-h-80 space-y-2 overflow-y-auto">{rows.slice(currentPage * 50, (currentPage + 1) * 50).map(item => <li key={item.url} className="rounded-lg border border-[var(--cx-line)] p-3"><strong>{item.name}</strong>{item.sku_id && <p className="text-[var(--cx-muted)]">SKU: {item.sku_id}</p>}<p>{item.prices_clp.length > 1 ? 'Precios publicados: ' : 'Precio publicado: '}{item.prices_clp.map(price => formatMoney(price)).join(' · ')}</p>{item.prices_clp.length > 1 && <p className="text-[var(--cx-muted)]">Revisa las condiciones de cada precio antes de usarlo.</p>}{canRefresh && onUse && <div className="mt-2 flex flex-wrap gap-2">{item.prices_clp.map(price => <button key={price} type="button" className="rounded border border-[var(--cx-line)] px-3 py-2" onClick={() => { setOpen(false); onUse(item.name, price, { url: item.url, sku: item.sku_id ?? '', observedAt: catalog.data.observed_at }); }}>Usar {formatMoney(price)} {useLabel}</button>)}</div>}</li>)}</ul>
            {rows.length > 50 && <nav aria-label="Páginas de productos" className="flex items-center gap-3"><button type="button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)} className="rounded border border-[var(--cx-line)] px-3 py-2 disabled:opacity-50">Anterior</button><span>Página {currentPage + 1} de {Math.ceil(rows.length / 50)}</span><button type="button" disabled={(currentPage + 1) * 50 >= rows.length} onClick={() => setPage(currentPage + 1)} className="rounded border border-[var(--cx-line)] px-3 py-2 disabled:opacity-50">Siguiente</button></nav>}
          </>}
        </>}
      </div>
    </Modal>
  </>;
}
