import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import * as api from '../services/api';
import { formatMoney } from '../utils/money';

export function SodimacIndex({ account, canRefresh, onUse, useLabel }: { account: string; canRefresh: boolean; onUse?: (name: string, price: string, details: { url: string; sku: string; observedAt: string | null }) => void; useLabel: string }) {
  const [input, setInput] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const client = useQueryClient();
  useEffect(() => { const timer = window.setTimeout(() => { setSearch(input.trim()); setPage(0); }, 300); return () => window.clearTimeout(timer); }, [input]);
  const prefix = ['sodimac-index', account];
  const catalog = useQuery({ queryKey: [...prefix, search, page], queryFn: () => api.getSodimacIndexedCatalog(search, page * 50), retry: false,
    refetchInterval: query => query.state.data?.status === 'updating' ? 3000 : false });
  const refresh = useMutation({ mutationFn: api.refreshSodimacIndexedCatalog, onSuccess: () => { void client.invalidateQueries({ queryKey: prefix }); } });
  const stop = useMutation({ mutationFn: api.stopSodimacIndexedCatalog, onSuccess: () => { void client.invalidateQueries({ queryKey: prefix }); } });
  const updating = refresh.isPending || catalog.data?.status === 'updating';
  const progress = catalog.data?.progress ?? [];
  const complete = progress.length > 0 && progress.every(item => item.total_pages > 0 && item.next_page > item.total_pages);
  return <div className="space-y-3">
    <p className="text-[var(--cx-muted)]">Productos de construcción y ferretería. Los precios son referencias y no modifican tus recursos.</p>
    {canRefresh && <div className="flex flex-wrap gap-2"><button type="button" disabled={updating} onClick={() => refresh.mutate()} className="rounded-lg bg-red-700 px-4 py-2 text-white disabled:opacity-50">{updating ? 'Actualizando…' : 'Actualizar productos'}</button>{updating && <button type="button" disabled={stop.isPending} onClick={() => stop.mutate()} className="rounded-lg border border-[var(--cx-line)] px-4 py-2">Detener actualización</button>}</div>}
    {updating && <p role="status">La actualización continúa en segundo plano; puedes seguir usando SEFEL.</p>}
    {(refresh.isError || stop.isError || catalog.data?.status === 'failed') && <p role="alert">La actualización no pudo completarse. Los productos guardados se conservan.</p>}
    {catalog.isError && <p role="alert">No se pudo leer el catálogo. <button type="button" className="underline" onClick={() => { void catalog.refetch(); }}>Reintentar</button></p>}
    {catalog.isPending && <p role="status">Cargando productos…</p>}
    {catalog.data && <>
      <p className="text-[var(--cx-muted)]">{complete ? 'Se recorrieron las páginas disponibles; el catálogo cambia con el tiempo.' : 'La cobertura todavía es parcial.'}{progress.some(item => item.limited) ? ' Algunas categorías alcanzaron el límite de consulta.' : ''}</p>
      <label className="block">Buscar producto <input value={input} maxLength={100} onChange={event => setInput(event.target.value)} className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] px-2 py-1" placeholder="Ej.: cemento, clavos o SKU" /></label>
      <p>{catalog.data.total} productos encontrados</p>
      <ul className="max-h-80 space-y-2 overflow-y-auto">{catalog.data.products.map(item => <li key={item.url} className="rounded-lg border border-[var(--cx-line)] p-3"><strong>{item.name}</strong>{item.sku_id && <p className="text-[var(--cx-muted)]">SKU: {item.sku_id}</p>}<p>Precio publicado: {item.prices_clp.map(price => formatMoney(price)).join(' · ')}</p><p className="text-[var(--cx-muted)]">Consultado: {new Date(item.observed_at).toLocaleString('es-CL')}</p>{item.prices_clp.length > 1 && <p>Revisa las condiciones de cada precio antes de usarlo.</p>}{canRefresh && onUse && <div className="mt-2 flex flex-wrap gap-2">{item.prices_clp.map(price => <button key={price} type="button" className="rounded border border-[var(--cx-line)] px-3 py-2" onClick={() => onUse(item.name, price, { url: item.url, sku: item.sku_id ?? '', observedAt: item.observed_at })}>Usar {formatMoney(price)} {useLabel}</button>)}</div>}</li>)}</ul>
      {catalog.data.total > 50 && <nav aria-label="Páginas de productos" className="flex items-center gap-3"><button type="button" disabled={page === 0} onClick={() => setPage(page - 1)} className="rounded border border-[var(--cx-line)] px-3 py-2 disabled:opacity-50">Anterior</button><span>Página {page + 1} de {Math.ceil(catalog.data.total / 50)}</span><button type="button" disabled={(page + 1) * 50 >= catalog.data.total} onClick={() => setPage(page + 1)} className="rounded border border-[var(--cx-line)] px-3 py-2 disabled:opacity-50">Siguiente</button></nav>}
    </>}
  </div>;
}
