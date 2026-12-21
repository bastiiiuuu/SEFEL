import { RefreshCatalogButton } from '../components/ui/RefreshCatalogButton';
import { RemoveCatalogButton } from '../components/ui/RemoveCatalogButton';
import { onlyActive } from '../utils/catalogOrder';
import { useLocation } from 'react-router-dom';
import { CatalogImport } from '../components/ui/CatalogImport';
import { useAuth } from '../hooks/useAuth';
import { formatFactor, formatUnitCost, formatResourcePrice } from '../utils/money';
import {
  Plus,
  Trash2,
  X,
  AlertCircle,
  CheckCircle2,
  PackagePlus,
  Edit2,
  Layers,
  DollarSign,
} from 'lucide-react';
import { useState, useMemo, useRef } from 'react';
import { Decimal } from 'decimal.js';
import type { EChartsOption } from 'echarts';
import {
  useAPUs,
  useAPUBreakdown,
  useAPUTemplateCost,
  useSaveAPU,
  useSetAPUComponent,
  useRemoveAPUComponent,
  useResources,
} from '../hooks/useQueries';
import type { APU, APUComponent, Resource } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard, GlassCardHeader, GlassCardContent } from '../components/ui/GlassCard';
import { GlassChart } from '../components/charts/GlassChart';
import { catalogCategoryColor } from '../components/charts/catalogColors';
import { useToast } from '../hooks/useToast';
import { APIError } from '../services/api';

function apuLoadProblem(error: unknown) {
  if (!(error instanceof APIError)) return 'No se pudo completar la consulta. Intenta actualizar.';
  if (error.code === 'CERTIFICATE') return 'No se pudo verificar la conexión segura con el servidor.';
  if (error.status === 0) return 'No se pudo conectar con el servidor. Revisa tu conexión.';
  if (error.status === 401) return 'La sesión necesita iniciarse nuevamente.';
  if (error.status === 403) return 'El servidor denegó el acceso a los APU.';
  if (error.status === 503) return 'El servicio está temporalmente no disponible.';
  if (error.status >= 500) return 'El servidor no pudo cargar los APU. Solicita revisar el servicio.';
  return 'El servidor no pudo completar la consulta de APU.';
}

export function APUPage() {
  const toast = useToast();
  const submittingRef = useRef(false);
  const { permissions } = useAuth();
  const canEdit = permissions.catalog;
  const [showActive, setShowActive] = useState(true);
  const searchLocation = useLocation();
  const initialSearch = (searchLocation.state as { search?: string } | null)?.search ?? '';
  const [searchState, setSearchState] = useState({ location: searchLocation.key, value: initialSearch });
  const search = searchState.location === searchLocation.key ? searchState.value : initialSearch;
  const setSearch = (value: string) => setSearchState({ location: searchLocation.key, value });
  const { data: apus, isLoading: loadingApus, error: apuError, refetch: refetchApus } = useAPUs();
  const { data: resources, error: resourcesError, refetch: refetchResources } = useResources();

  const [selectedApuId, setSelectedApuId] = useState<number | null>(null);
  const [editingApu, setEditingApu] = useState<APU | null>(null);

  const filteredApus = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (apus ?? []).filter((apu) => Boolean(apu.active) === showActive &&
      (!term || apu.code.toLowerCase().includes(term) || apu.name.toLowerCase().includes(term)))
      .sort((a, b) => b.id - a.id);
  }, [apus, search, showActive]);

  // Computed active APU (fallback to first available)
  const activeApu = filteredApus.find((apu) => apu.id === selectedApuId) ?? filteredApus[0] ?? null;
  const currentApuId = activeApu?.id ?? 0;
  const { data: breakdown, isLoading: loadingBreakdown, error: breakdownError, refetch: refetchBreakdown } = useAPUBreakdown(currentApuId);
  const { data: templateCost, isLoading: loadingCost, error: costError, refetch: refetchCost } = useAPUTemplateCost(currentApuId);

  // Modal Nuevo APU
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [formData, setFormData] = useState({
    code: '',
    name: '',
    unit: 'm²',
    active: true,
  });
  const [formError, setFormError] = useState('');
  const [formSuccess, setFormSuccess] = useState('');

  // Form Agregar Componente Insumo
  const [selectedResourceId, setSelectedResourceId] = useState('');
  const [consumption, setConsumption] = useState('1.0');
  const [componentError, setComponentError] = useState('');

  const saveApuMutation = useSaveAPU();
  const setComponentMutation = useSetAPUComponent();
  const removeComponentMutation = useRemoveAPUComponent();

  const handleOpenCreate = () => {
    if (!canEdit) return;
    setEditingApu(null);
    setFormData({
      code: '',
      name: '',
      unit: 'm²',
      active: true,
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleOpenEdit = (apu: APU) => {
    if (!canEdit) return;
    setEditingApu(apu);
    setFormData({
      code: apu.code,
      name: apu.name,
      unit: apu.unit,
      active: Boolean(apu.active),
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleSaveAPU = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit || submittingRef.current) return;
    setFormError('');
    setFormSuccess('');

    if (!formData.name.trim()) {
      setFormError('El nombre del APU es obligatorio.');
      return;
    }
    if (!formData.unit.trim()) {
      setFormError('La unidad es obligatoria.');
      return;
    }

    submittingRef.current = true;
    try {
      const resAid = await saveApuMutation.mutateAsync({
        code: editingApu ? formData.code.trim() : '',
        name: formData.name.trim(),
        unit: formData.unit.trim(),
        active: formData.active,
        aid: editingApu ? editingApu.id : undefined,
      });

      setFormSuccess(editingApu ? 'APU modificado exitosamente.' : 'APU creado exitosamente.');
      toast.success(editingApu ? 'APU modificado.' : 'APU creado. Se muestra primero cuando coincide con la búsqueda.', 'APU');
      setShowActive(formData.active);
      setSelectedApuId(editingApu ? editingApu.id : resAid);
      setIsModalOpen(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error al guardar el APU.');
    } finally {
      submittingRef.current = false;
    }
  };

  const handleAddComponent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit) return;
    if (!activeApu || !selectedResourceId) return;
    setComponentError('');

    if (!consumption || isNaN(Number(consumption)) || Number(consumption) <= 0) {
      setComponentError('Ingrese un rendimiento/consumo positivo mayor a cero.');
      return;
    }

    try {
      await setComponentMutation.mutateAsync({
        aid: activeApu.id,
        rid: parseInt(selectedResourceId, 10),
        consumption: new Decimal(consumption),
      });
      setSelectedResourceId('');
      setConsumption('1.0');
    } catch (err) {
      setComponentError(err instanceof Error ? err.message : 'Error al agregar insumo al APU.');
    }
  };

  const handleRemoveComponent = async (rid: number) => {
    if (!canEdit) return;
    if (!activeApu) return;
    try {
      await removeComponentMutation.mutateAsync({
        aid: activeApu.id,
        rid,
      });
    } catch (err) {
      setComponentError(err instanceof Error ? err.message : 'Error al quitar insumo del APU.');
    }
  };

  // Resource options for custom GlassSelect
  const resourceOptions = useMemo(() => {
    return onlyActive(resources ?? []).map((r: Resource) => ({
      value: String(r.id),
      label: `${r.code} · ${r.name}`,
      description: `[${r.category}] ${r.unit} — ${formatResourcePrice(r.price)}`,
    }));
  }, [resources]);

  // Donut chart of components breakdown
  // Subtotales desagregados por categoría (Materiales, Mano de obra, Equipos, Herramientas, etc.)
  const categorySubtotals = useMemo(() => {
    if (!breakdown || breakdown.length === 0) return {};
    const res: Record<string, Decimal> = {};
    breakdown.forEach((c) => {
      const cat = c.category || 'Otros';
      const part = new Decimal(c.partial || 0);
      res[cat] = (res[cat] || new Decimal(0)).plus(part);
    });
    return res;
  }, [breakdown]);

  const breakdownTotal = useMemo(
    () => Object.values(categorySubtotals).reduce((sum, value) => sum.plus(value), new Decimal(0)),
    [categorySubtotals]
  );
  const breakdownChartOption = useMemo<EChartsOption>(() => {
    const data = Object.entries(categorySubtotals)
      .filter(([, total]) => !total.isZero())
      .map(([name, total]) => ({
        name,
        value: total.toNumber(),
        itemStyle: { color: catalogCategoryColor(name) },
      }));
    if (!data.length) return {};

    return {
      tooltip: {
        trigger: 'item',
        renderMode: 'richText',
        formatter: (params: unknown) => {
          const { name, percent } = params as { name: string; percent: number };
          return `${name}\n${formatUnitCost(categorySubtotals[name])} (${percent} %)`;
        },
      },
      series: [
        {
          name: 'Composición del costo',
          type: 'pie',
          radius: ['58%', '84%'],
          center: ['50%', '50%'],
          itemStyle: { borderRadius: 4 },
          label: { show: false },
          labelLine: { show: false },
          data,
        },
      ],
    };
  }, [categorySubtotals]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-gray-900 dark:text-white">
            Análisis de Precios Unitarios (APU)
          </h2>
          <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
            Estructuración detallada de costos directos, rendimientos e insumos por partida
          </p>
        </div>
        <RefreshCatalogButton queryKey={['apus', 'apu_breakdown', 'apu_cost']} />
        {canEdit && <CatalogImport catalog="apu" />}
        <button
          onClick={handleOpenCreate}
          disabled={!canEdit}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Plus className="h-4 w-4" />
          <span>Nuevo APU</span>
        </button>
      </div>

      {apuError && (
        <div role="alert" className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">
            No se pudieron cargar los APU. {apuLoadProblem(apuError)}{' '}
            <button type="button" className="underline" onClick={() => { void refetchApus(); }}>Reintentar</button>
          </span>
        </div>
      )}

      {/* Main Grid: Catalog Left (1 col) & Breakdown Detail Right (2 cols) */}
      <div className="atelier-apu">
        {/* Left Column: APU Catalog List */}
        <div className="atelier-apu-index">
          <GlassCard className="flex min-w-0 flex-col">
            <GlassCardHeader
              title={
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-red-400" />
                  <span>Catálogo de APU</span>
                </div>
              }
              subtitle={`${filteredApus.length} análisis disponibles`}
            />

            <div className="border-b border-white/5 p-3">
              <SearchInput
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onClear={() => setSearch('')}
                placeholder="Buscar por código o descripción..."
              />
              <div className="mt-2 flex gap-2" role="group" aria-label="Estado de APU">
                {[true, false].map((active) => (
                  <button key={String(active)} type="button" aria-pressed={showActive === active}
                    onClick={() => setShowActive(active)}
                    className={`rounded-lg border px-3 py-2 text-xs ${showActive === active ? 'border-red-500 text-[var(--cx-ink)]' : 'border-[var(--cx-line)] text-[var(--cx-muted)]'}`}>
                    {active ? 'Activos' : 'Inactivos'}
                  </button>
                ))}
              </div>
            </div>

            <GlassCardContent className="scrollbar-thin scrollbar-thumb-white/10 flex-1 space-y-1 overflow-y-auto p-2">
              {loadingApus ? (
                <div className="py-12 text-center text-xs text-gray-700 dark:text-gray-300">
                  Cargando catálogo APU...
                </div>
              ) : apuError ? null : filteredApus.length === 0 ? (
                <div className="py-12 text-center text-xs text-gray-700 dark:text-gray-300">
                  No se encontraron análisis.
                </div>
              ) : (
                filteredApus.map((apu) => {
                  const isSelected = activeApu?.id === apu.id;
                  return (
                    <button
                      key={apu.id}
                      onClick={() => setSelectedApuId(apu.id)}
                      className={`w-full rounded-xl border p-3 text-left transition-all ${
                        isSelected
                          ? 'border-red-500/40 bg-gradient-to-r from-red-600/20 to-red-600/5 text-white shadow-sm'
                          : 'border-transparent text-[var(--cx-muted)] hover:bg-[var(--cx-glow)] hover:text-[var(--cx-ink)]'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold text-red-800 dark:text-red-300">{apu.code}</span>
                        <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-[var(--cx-muted)]">
                          {apu.unit}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-1 text-xs font-medium text-[var(--cx-ink)]">
                        {apu.name}
                      </p>
                    </button>
                  );
                })
              )}
            </GlassCardContent>
          </GlassCard>
        </div>

        {/* Right Column: APU Detail & Components Breakdown */}
        <div className="atelier-apu-detail">
          <GlassCard className="flex min-w-0 flex-col">
            {activeApu ? (
              <div className="flex h-full flex-col">
                {/* APU Header with Costo Unitario Base */}
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-gray-200/80 p-5 dark:border-white/10">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md border border-red-500/30 bg-red-600/20 px-2 py-0.5 font-mono text-xs font-bold text-red-500 dark:text-red-400">
                        {activeApu.code}
                      </span>
                      <h3 className="text-base font-bold text-gray-900 dark:text-white">
                        {activeApu.name}
                      </h3>
                    </div>
                    <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                      Unidad de cubicación:{' '}
                      <span className="font-semibold text-gray-800 dark:text-gray-200">
                        {activeApu.unit}
                      </span>
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <button
                      onClick={() => handleOpenEdit(activeApu)}
                      disabled={!canEdit}
                      className="flex items-center gap-1.5 rounded-xl border border-gray-200 bg-white/60 px-3 py-1.5 text-xs font-medium text-gray-700 transition-colors hover:bg-white hover:text-gray-900 dark:border-white/10 dark:bg-white/5 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      <span>Editar</span>
                    </button>
                    <RemoveCatalogButton catalog="apu_catalog" id={activeApu.id} name={activeApu.name} disabled={!canEdit} />

                    {/* Prominent Unit Cost */}
                    <div className="rounded-xl border border-red-500/30 bg-gradient-to-br from-red-100/50 to-white px-4 py-2 text-right shadow-lg shadow-red-950/10 dark:from-red-950/40 dark:to-slate-900 dark:shadow-red-950/20">
                      <span className="block text-[10px] font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                        Costo Unitario Base
                      </span>
                      <span className="font-mono text-xl font-bold tabular-nums text-gray-900 dark:text-white">
                        {costError ? 'No disponible' : loadingCost || templateCost == null ? 'Cargando…' : formatUnitCost(templateCost)}
                        <span className="ml-1 text-xs font-normal text-gray-500 dark:text-gray-400">
                          / {activeApu.unit}
                        </span>
                      </span>
                    </div>
                  </div>
                </div>

                {(breakdownError || costError || resourcesError) && (
                  <div role="alert" className="mx-5 mt-3 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
                    {breakdownError && <p>No se pudieron cargar los componentes. {apuLoadProblem(breakdownError)}</p>}
                    {costError && <p>No se pudo cargar el costo unitario. {apuLoadProblem(costError)}</p>}
                    {resourcesError && <p>No se pudieron cargar los recursos disponibles. {apuLoadProblem(resourcesError)}</p>}
                    <button type="button" className="mt-1 underline" onClick={() => {
                      if (breakdownError) void refetchBreakdown();
                      if (costError) void refetchCost();
                      if (resourcesError) void refetchResources();
                    }}>Reintentar</button>
                  </div>
                )}

                {/* La leyenda conserva los importes exactos, incluso para valores subcentavo. */}
                <section className="border-b px-5 py-4 [background:var(--color-surface-opaque)] [border-color:var(--color-border)]" aria-label="Composición de costo unitario directo">
                  <div className="flex items-center gap-2 text-sm font-semibold [color:var(--color-text)]">
                    <DollarSign className="h-4 w-4 [color:var(--color-text-secondary)]" />
                    <span>Composición de costo unitario directo</span>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-4">
                    <div className="relative h-36 w-36 shrink-0">
                      <GlassChart
                        option={breakdownChartOption}
                        height={144}
                        loading={loadingBreakdown}
                        isEmpty={Object.keys(breakdownChartOption).length === 0}
                        emptyMessage={breakdownError ? 'Datos no disponibles' : 'Sin costos'}
                      />
                      {!loadingBreakdown && Object.keys(breakdownChartOption).length > 0 && (
                        <div className="pointer-events-none absolute inset-0 flex items-center justify-center break-all px-5 text-center text-xs font-semibold tabular-nums [color:var(--color-text)]">
                          {formatUnitCost(breakdownTotal)}
                        </div>
                      )}
                    </div>
                    <ul className="min-w-48 flex-1 space-y-2 text-sm [color:var(--color-text)]">
                      {Object.entries(categorySubtotals).filter(([, total]) => !total.isZero()).map(([name, total]) => {
                        const percentage = breakdownTotal.isZero() ? '0' : total.dividedBy(breakdownTotal).times(100).toDecimalPlaces(1).toString();
                        return (
                          <li key={name} className="flex items-center justify-between gap-3">
                            <span className="flex min-w-0 items-center gap-2"><span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: catalogCategoryColor(name) }} />{name}</span>
                            <span className="whitespace-nowrap text-right tabular-nums">{formatUnitCost(total)} <span className="[color:var(--color-text-secondary)]">({percentage.replace('.', ',')} %)</span></span>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                </section>

                {componentError && (
                  <div className="mx-5 mt-3 flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-2 text-xs text-red-600 dark:text-red-300">
                    <AlertCircle className="h-4 w-4 flex-shrink-0" />
                    <span>{componentError}</span>
                  </div>
                )}

                {/* Form Add Component with GlassSelect */}
                <form
                  onSubmit={(e) => {
                    void handleAddComponent(e);
                  }}
                  className="mx-5 my-3 flex flex-wrap items-end gap-3 rounded-xl border border-gray-200 bg-white/70 p-4 backdrop-blur-md dark:border-white/10 dark:bg-slate-900/60"
                >
                  <fieldset disabled={!canEdit} className="flex w-full flex-wrap items-end gap-3">
                    <div className="min-w-[240px] flex-1">
                      <GlassSelect
                        label="Agregar Recurso / Insumo al APU"
                        options={resourceOptions}
                        value={selectedResourceId}
                        onValueChange={setSelectedResourceId}
                        placeholder="Seleccionar insumo del catálogo..."
                      />
                    </div>

                    <div className="w-32">
                      <label
                        htmlFor="apu-consumption-input"
                        className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300"
                      >
                        Consumo
                      </label>
                      <input
                        id="apu-consumption-input"
                        type="number"
                        step="0.000001"
                        min="0.000001"
                        value={consumption}
                        onChange={(e) => setConsumption(e.target.value)}
                        className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2 font-mono text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-red-500/50 dark:border-white/10 dark:bg-slate-900/80 dark:text-white"
                        required
                      />
                    </div>

                    <button
                      type="submit"
                      disabled={!canEdit || setComponentMutation.isPending || !selectedResourceId}
                      className="flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                    >
                      <PackagePlus className="h-4 w-4" />
                      <span>
                        {setComponentMutation.isPending ? 'Guardando...' : 'Agregar Insumo'}
                      </span>
                    </button>
                  </fieldset>
                </form>

                {/* Components Table */}
                <div className="flex flex-1 flex-col overflow-hidden px-5 pb-5">
                  <div className="flex flex-1 flex-col overflow-hidden rounded-xl border border-gray-200 bg-white/40 backdrop-blur-md dark:border-white/10 dark:bg-slate-900/40">
                    <div className="flex-1 overflow-x-auto">
                      <table className="w-full text-left">
                        <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                          <tr>
                            <th className="px-3 py-2.5">Código</th>
                            <th className="px-3 py-2.5">Recurso</th>
                            <th className="px-3 py-2.5">Categoría</th>
                            <th className="px-3 py-2.5">Unidad</th>
                            <th className="px-3 py-2.5 text-right">Consumo</th>
                            <th className="px-3 py-2.5 text-right">Precio Unit.</th>
                            <th className="px-3 py-2.5 text-right">Parcial CLP</th>
                            <th className="px-3 py-2.5 text-center">Acción</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                          {loadingBreakdown ? (
                            <tr>
                              <td colSpan={8} className="px-3 py-10 text-center text-gray-700 dark:text-gray-300">
                                Cargando componentes...
                              </td>
                            </tr>
                          ) : breakdownError ? (
                            <tr><td colSpan={8} className="px-3 py-10 text-center text-red-700 dark:text-red-300">No se pudieron cargar los componentes.</td></tr>
                          ) : !breakdown || breakdown.length === 0 ? (
                            <tr>
                              <td colSpan={8} className="px-3 py-10 text-center text-gray-700 dark:text-gray-300">
                                Este APU aún no tiene recursos ni mano de obra asignados.
                              </td>
                            </tr>
                          ) : (
                            breakdown.map((c: APUComponent) => (
                              <tr
                                key={c.id || c.code}
                                className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5"
                              >
                                <td className="px-3 py-2.5 font-mono font-semibold text-red-600 dark:text-red-400">
                                  {c.code}
                                </td>
                                <td className="px-3 py-2.5 font-medium text-gray-900 dark:text-gray-200">
                                  {c.name}
                                </td>
                                <td className="px-3 py-2.5">
                                  <span className="rounded-full border border-gray-200 bg-gray-100/80 px-2 py-0.5 text-[10px] text-gray-700 dark:border-white/10 dark:bg-white/5 dark:text-gray-300">
                                    {c.category}
                                  </span>
                                </td>
                                <td className="px-3 py-2.5 text-gray-500 dark:text-gray-400">
                                  {c.unit}
                                </td>
                                <td className="px-3 py-2.5 text-right font-mono tabular-nums text-gray-900 dark:text-white">
                                  {formatFactor(c.consumption)}
                                </td>
                                <td className="px-3 py-2.5 text-right font-mono tabular-nums text-gray-700 dark:text-gray-300">
                                  {formatResourcePrice(c.price)}
                                </td>
                                <td className="px-3 py-2.5 text-right font-mono font-bold tabular-nums text-gray-900 dark:text-white">
                                  {formatUnitCost(c.partial)}
                                </td>
                                <td className="px-3 py-2.5 text-center">
                                  <div className="flex items-center justify-center gap-1">
                                    <button
                                      type="button"
                                      onClick={() => {
                                        const val = prompt(
                                          'Nuevo rendimiento/consumo para ' + c.name,
                                          c.consumption?.toString()
                                        );
                                        if (val && !isNaN(Number(val)) && Number(val) > 0) {
                                          void setComponentMutation.mutateAsync({
                                            aid: activeApu.id,
                                            rid: c.id,
                                            consumption: val,
                                          });
                                        }
                                      }}
                                      disabled={!canEdit || setComponentMutation.isPending}
                                      className="rounded-md p-1 text-gray-700 dark:text-gray-300 transition-colors hover:bg-white/5 hover:text-blue-400"
                                      title="Editar consumo"
                                    >
                                      <Edit2 className="h-3.5 w-3.5" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => {
                                        void handleRemoveComponent(c.id);
                                      }}
                                      disabled={!canEdit || removeComponentMutation.isPending}
                                      className="rounded-md p-1 text-gray-700 dark:text-gray-300 transition-colors hover:bg-white/5 hover:text-red-400"
                                      title="Quitar del APU"
                                    >
                                      <Trash2 className="h-3.5 w-3.5" />
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>

                    {/* Desglose y Subtotales por Categoría */}
                    {breakdown && breakdown.length > 0 && (
                      <div className="border-t border-gray-200/80 bg-gray-50/70 p-3 dark:border-white/10 dark:bg-slate-950/60">
                        <span className="mb-2 block text-[10px] font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                          Subtotales por Categoría de Insumo
                        </span>
                        <div className="flex flex-wrap items-center gap-3 text-xs">
                          {Object.entries(categorySubtotals).map(([catName, catTotal]) => (
                            <div
                              key={catName}
                              className="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white/60 px-2.5 py-1 font-medium dark:border-white/10 dark:bg-white/5"
                            >
                              <span className="text-gray-600 dark:text-gray-300">{catName}:</span>
                              <span className="font-mono font-bold text-gray-900 dark:text-white">
                                {formatUnitCost(catTotal)}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex h-full flex-col items-center justify-center text-center text-gray-700 dark:text-gray-300">
                <p>Seleccione un APU del catálogo lateral.</p>
              </div>
            )}
          </GlassCard>
        </div>
      </div>

      {/* Modal Crear / Editar APU */}
      {isModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card border-white/12 w-full max-w-md rounded-2xl border bg-slate-900/95 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-4">
              <h3 className="text-base font-bold text-white">
                {editingApu
                  ? `Editar APU: ${editingApu.code || editingApu.name}`
                  : 'Nuevo Análisis de Precios Unitarios'}
              </h3>
              <button
                onClick={() => setIsModalOpen(false)}
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {formError && (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            {formSuccess && (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
                <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                <span>{formSuccess}</span>
              </div>
            )}

            <form
              onSubmit={(e) => {
                void handleSaveAPU(e);
              }}
              className="space-y-4"
            >
              <fieldset disabled={!canEdit}>
                <div>
                  <div className="mb-1 flex items-center justify-between">
                    <label
                      htmlFor="apu-code"
                      className="block text-xs font-semibold uppercase tracking-wider text-gray-300"
                    >
                      Código
                    </label>
                    <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-400">
                      {editingApu ? 'Asignado' : 'Automático'}
                    </span>
                  </div>
                  <input
                    id="apu-code"
                    type="text"
                    value={
                      editingApu
                        ? formData.code
                        : 'El código se generará automáticamente al guardar'
                    }
                    readOnly
                    disabled
                    className="w-full cursor-not-allowed rounded-lg border border-white/10 bg-slate-900/60 px-3 py-2 font-mono text-sm text-gray-300 opacity-80 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="apu-name"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Nombre descriptivo del APU *
                  </label>
                  <input
                    id="apu-name"
                    type="text"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="ej. Hormigón para cimientos H-20"
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <div>
                  <label
                    htmlFor="apu-unit"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Unidad de Medida *
                  </label>
                  <input
                    id="apu-unit"
                    type="text"
                    value={formData.unit}
                    onChange={(e) => setFormData({ ...formData, unit: e.target.value })}
                    placeholder="ej. m³, m², ml, un"
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <div className="flex items-center gap-2 pt-2">
                  <input
                    type="checkbox"
                    id="activeApu"
                    checked={formData.active}
                    onChange={(e) => setFormData({ ...formData, active: e.target.checked })}
                    className="h-4 w-4 rounded border-white/20 bg-slate-900 text-red-600 focus:ring-red-500"
                  />
                  <label htmlFor="activeApu" className="text-xs text-gray-300">
                    APU activo para presupuestación
                  </label>
                </div>

                <div className="flex justify-end gap-3 border-t border-white/10 pt-4">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                    disabled={!canEdit || saveApuMutation.isPending}
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500"
                    disabled={!canEdit || saveApuMutation.isPending}
                  >
                    {saveApuMutation.isPending
                      ? 'Guardando...'
                      : editingApu
                        ? 'Guardar Cambios'
                        : 'Crear APU'}
                  </button>
                </div>
              </fieldset>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
