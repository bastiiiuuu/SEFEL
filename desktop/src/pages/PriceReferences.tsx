import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { ReferenceRegistration } from './ReferenceRegistration';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import { getPriceReferenceImpact, getPriceReferences } from '../services/api';
import type { PriceReference } from '../services/api';
import type { Resource } from '../types/api';
import { formatMoney, formatResourcePrice } from '../utils/money';

/** Presenta observaciones registradas sin cambiar el precio maestro ni presupuestos. */
export function PriceReferences({ resource, canEdit, onClose }: { resource: Resource; canEdit: boolean; onClose: () => void }) {
  const { user } = useAuth();
  const [selected, setSelected] = useState<PriceReference | null>(null);
  const [search, setSearch] = useState('');
  const references = useQuery({
    queryKey: ['price-references', user?.name, resource.id],
    queryFn: () => getPriceReferences(resource.id),
    retry: false,
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
  });
  const term = search.trim().toLocaleLowerCase('es');
  const visible = [...(references.data ?? [])]
    .filter((reference) => `${reference.source} ${reference.sku_id}`.toLocaleLowerCase('es').includes(term))
    .sort((a, b) => b.observed_at.localeCompare(a.observed_at) || b.id - a.id);
  return <Modal isOpen onClose={onClose} title={`Referencias de ${resource.name}`}>
    <div className="space-y-3">
      <p className="text-sm text-[var(--cx-muted)]">Precios observados en fuentes externas. Son referenciales y no modifican el catálogo ni los presupuestos emitidos.</p>
      <p className="text-sm text-[var(--cx-muted)]">Actualizar la lista consulta las referencias guardadas; no consulta precios en vivo a los proveedores.</p>
      <div className="flex flex-wrap gap-2">
        <label className="text-sm">Buscar por proveedor o SKU <input value={search} onChange={(event) => setSearch(event.target.value)} className="ml-2 rounded border border-[var(--cx-line)] bg-transparent px-2 py-1" /></label>
        <button type="button" disabled={references.isFetching} onClick={() => { setSelected(null); void references.refetch(); }} className="rounded border border-[var(--cx-line)] px-3 py-1 text-sm disabled:opacity-50">{references.isFetching ? 'Actualizando…' : 'Actualizar lista'}</button>
      </div>
      {references.isLoading && <p role="status">Cargando referencias…</p>}
      {references.isError && <div role="alert">No se pudieron consultar las referencias. <button type="button" onClick={() => { void references.refetch(); }}>Reintentar</button></div>}
      {!references.isLoading && !references.isError && references.data?.length === 0 && <p>No hay referencias registradas para este recurso.</p>}
      {!references.isLoading && !references.isError && references.data?.length !== 0 && visible.length === 0 && <p>No hay referencias que coincidan con la búsqueda.</p>}
      {!references.isError && <ul className="space-y-2">{visible.map(reference => <li key={reference.id} className="rounded-lg border border-[var(--cx-line)] p-3 text-sm">
        <p><strong>{reference.source}</strong> · SKU {reference.sku_id} · Observado: {reference.observed_at}</p>
        <p>{formatMoney(reference.price_clp)} CLP por {reference.package_quantity} {reference.package_unit}</p>
        <p>Referencia por {reference.target_unit}: {formatResourcePrice(reference.normalized_unit_price)} CLP</p>
        <p className="break-all">Fuente: {reference.url}</p>
        <button type="button" onClick={() => setSelected(reference)}>Consultar impacto</button>
      </li>)}</ul>}
      {selected && !references.isError && <ReferenceImpact key={selected.id} account={user?.name} reference={selected} />}
      {canEdit && user && <ReferenceRegistration account={user.name} resourceId={resource.id} refresh={async () => !(await references.refetch()).isError} />}
    </div>
  </Modal>;
}

function ReferenceImpact({ account, reference }: { account: string | undefined; reference: PriceReference }) {
  const impact = useQuery({
    queryKey: ['price-reference-impact', account, reference.resource_id, reference.id, reference.normalized_unit_price],
    queryFn: () => getPriceReferenceImpact(reference.resource_id, reference.normalized_unit_price),
    retry: false, refetchOnWindowFocus: true, refetchOnReconnect: true,
  });
  return <section aria-label="Impacto referencial" className="space-y-2 rounded-lg border border-[var(--cx-line)] p-3 text-sm">
    <h3 className="font-semibold">Impacto referencial · SKU {reference.sku_id}</h3>
    {impact.isLoading && <p role="status">Calculando impacto…</p>}
    {impact.isError && <p role="alert">No se pudo consultar el impacto. Revise sus permisos y conexión.</p>}
    {!impact.isError && impact.data && <>
      <p>Precio actual: {formatResourcePrice(impact.data.current_master_price)} · Referencia: {formatResourcePrice(impact.data.candidate_unit_price)} · Diferencia: {formatResourcePrice(impact.data.delta)}</p>
      <p>APU relacionados: {impact.data.affected_apus.length === 0 ? 'Ninguno' : impact.data.affected_apus.map(item => `${item.code} · ${item.name}`).join(', ')}</p>
      <p>Presupuestos en elaboración visibles: {impact.data.affected_draft_budgets.length === 0 ? 'Ninguno disponible' : impact.data.affected_draft_budgets.map(item => `${item.code} · ${item.project}`).join(', ')}</p>
      <p>Consulta informativa; no se modifican precios ni documentos emitidos.</p>
    </>}
  </section>;
}
