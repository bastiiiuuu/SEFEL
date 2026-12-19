import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import * as api from '../services/api';
import { formatCubication } from '../utils/money';

export function FieldBudgetItems({ projectId, baseBudgetId, account }: {
  projectId: number; baseBudgetId: number | null; account: string;
}) {
  const [selected, setSelected] = useState('');
  const capabilities = useQuery({ queryKey: ['client-capabilities', account], queryFn: api.getClientCapabilities, retry: false });
  const supported = capabilities.data?.includes('project-budget-items-v1') === true;
  const links = useQuery({ queryKey: ['field-budget-links', account, projectId], queryFn: () => api.getProjectBudgetLinks(projectId), enabled: supported, retry: false });
  const options = [
    ...(baseBudgetId ? [{ id: baseBudgetId, label: 'Presupuesto base' }] : []),
    ...(links.isError ? [] : links.data ?? []).filter((link) => link.status === 'Emitido' && link.id !== baseBudgetId).map((link) => ({ id: link.id, label: `${link.code} · ${link.project}` })),
  ];
  const budgetId = options.find((option) => String(option.id) === selected)?.id ?? options[0]?.id ?? 0;
  const detail = useQuery({ queryKey: ['field-budget-items', account, projectId, budgetId], queryFn: () => api.getProjectBudgetItems(projectId, budgetId), enabled: supported && budgetId > 0, retry: false });

  if (capabilities.isPending) return <p role="status">Comprobando presupuestos autorizados…</p>;
  if (capabilities.isError) return <p role="alert">No se pudo comprobar la compatibilidad del servidor. <button type="button" className="underline" onClick={() => { void capabilities.refetch(); }}>Reintentar</button></p>;
  if (!supported) return <p>Esta consulta necesita una versión compatible del servidor.</p>;
  return <section aria-label="Presupuestos autorizados" className="space-y-3 py-4 text-[var(--cx-ink)]">
    <h3 className="font-semibold">Presupuestos autorizados</h3>
    <p className="text-sm text-[var(--cx-muted)]">Partidas y cantidades de presupuestos emitidos asociados a esta obra.</p>
    {links.isLoading && <p role="status">Cargando presupuestos…</p>}
    {links.isError && <p role="alert">No se pudieron consultar los presupuestos asociados. <button type="button" className="underline" onClick={() => { void links.refetch(); }}>Reintentar asociaciones</button></p>}
    {!links.isLoading && !links.isError && options.length === 0 && <p>No hay presupuestos emitidos disponibles para esta obra.</p>}
    {options.length > 0 && <label className="block">Presupuesto <select value={String(budgetId)} onChange={(event) => setSelected(event.target.value)} className="ml-2 rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2">{options.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}</select></label>}
    {detail.isLoading && budgetId > 0 && <p role="status">Cargando partidas…</p>}
    {detail.isError && <p role="alert">No se pudieron consultar las partidas. El presupuesto podría no estar emitido o disponible para esta obra. <button type="button" className="underline" onClick={() => { void detail.refetch(); }}>Reintentar partidas</button></p>}
    {!detail.isError && detail.data && <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Código</th><th>Partida</th><th>Unidad</th><th>Cantidad</th></tr></thead><tbody>{detail.data.lines.map((line) => <tr key={line.line_id}><td>{line.code}</td><td>{line.name}</td><td>{line.unit}</td><td>{formatCubication(line.quantity)}</td></tr>)}</tbody></table>{detail.data.lines.length === 0 && <p>El presupuesto no tiene partidas.</p>}</div>}
  </section>;
}
