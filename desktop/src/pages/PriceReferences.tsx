import { useQuery } from '@tanstack/react-query';
import { ReferenceRegistration } from './ReferenceRegistration';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import { getPriceReferences } from '../services/api';
import type { Resource } from '../types/api';
import { formatMoney, formatResourcePrice } from '../utils/money';

/** Presenta observaciones registradas sin cambiar el precio maestro ni presupuestos. */
export function PriceReferences({ resource, canEdit, onClose }: { resource: Resource; canEdit: boolean; onClose: () => void }) {
  const { user } = useAuth();
  const references = useQuery({
    queryKey: ['price-references', user?.name, resource.id],
    queryFn: () => getPriceReferences(resource.id),
    retry: false,
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
  });
  return <Modal isOpen onClose={onClose} title={`Referencias de ${resource.name}`}>
    <div className="space-y-3">
      <p className="text-sm text-[var(--cx-muted)]">Precios observados en fuentes externas. Son referenciales y no modifican el catálogo ni los presupuestos emitidos.</p>
      {references.isLoading && <p role="status">Cargando referencias…</p>}
      {references.isError && <div role="alert">No se pudieron consultar las referencias. <button type="button" onClick={() => { void references.refetch(); }}>Reintentar</button></div>}
      {!references.isLoading && !references.isError && references.data?.length === 0 && <p>No hay referencias registradas para este recurso.</p>}
      {!references.isError && <ul className="space-y-2">{references.data?.map(reference => <li key={reference.id} className="rounded-lg border border-[var(--cx-line)] p-3 text-sm">
        <p><strong>{reference.source}</strong> · SKU {reference.sku_id} · {reference.observed_at}</p>
        <p>{formatMoney(reference.price_clp)} CLP por {reference.package_quantity} {reference.package_unit}</p>
        <p>Referencia por {reference.target_unit}: {formatResourcePrice(reference.normalized_unit_price)} CLP</p>
        <p className="break-all">Fuente: {reference.url}</p>
      </li>)}</ul>}
      {canEdit && user && <ReferenceRegistration account={user.name} resourceId={resource.id} refresh={async () => !(await references.refetch()).isError} />}
    </div>
  </Modal>;
}
