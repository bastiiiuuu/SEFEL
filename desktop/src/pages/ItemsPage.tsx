import { RefreshCatalogButton } from '../components/ui/RefreshCatalogButton';
import { RemoveCatalogButton } from '../components/ui/RemoveCatalogButton';
import { onlyActive } from '../utils/catalogOrder';
import { useLocation } from 'react-router-dom';
import { CatalogImport } from '../components/ui/CatalogImport';
import { useAuth } from '../hooks/useAuth';
import { formatMoney, formatFactor } from '../utils/money';
import { Plus, Edit2, AlertCircle, CheckCircle2, X, Link as LinkIcon, Trash2 } from 'lucide-react';
import { useState, useMemo, useRef } from 'react';
import {
  useItems,
  useSaveItem,
  useAPUs,
  useItemAPUs,
  useItemCost,
  useLinkAPU,
  useUnlinkAPU,
} from '../hooks/useQueries';
import type { Item, APU } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard } from '../components/ui/GlassCard';
import { useToast } from '../hooks/useToast';

export function ItemsPage() {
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
  const { data: items, isLoading, error } = useItems();
  const { data: allApus } = useAPUs();

  // Modal Crear / Editar Partida
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<Item | null>(null);
  const [formData, setFormData] = useState({
    code: '',
    name: '',
    description: '',
    unit: 'm²',
    active: true,
    createApu: true,
  });
  const [formError, setFormError] = useState('');
  const [formSuccess, setFormSuccess] = useState('');

  // Drawer / Modal Detalle APU
  const [selectedItemForApu, setSelectedItemForApu] = useState<Item | null>(null);
  const [selectedApuId, setSelectedApuId] = useState('');
  const [apuFactor, setApuFactor] = useState('1.0');
  const [linkError, setLinkError] = useState('');

  const saveMutation = useSaveItem();
  const linkMutation = useLinkAPU();
  const unlinkMutation = useUnlinkAPU();

  const { data: linkedApus, isLoading: loadingLinkedApus } = useItemAPUs(
    selectedItemForApu?.id ?? 0
  );
  const { data: itemCost } = useItemCost(selectedItemForApu?.id ?? 0);

  // APU select options
  const apuOptions = useMemo(() => {
    return onlyActive(allApus ?? []).map((a: APU) => ({
      value: String(a.id),
      label: `${a.code} · ${a.name}`,
      description: `Unidad: ${a.unit}`,
    }));
  }, [allApus]);

  const handleOpenCreate = () => {
    if (!canEdit) return;
    setEditingItem(null);
    setFormData({
      code: '',
      name: '',
      description: '',
      unit: 'm²',
      active: true,
      createApu: true,
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleOpenEdit = (item: Item) => {
    if (!canEdit) return;
    setEditingItem(item);
    setFormData({
      code: item.code,
      name: item.name,
      description: item.description,
      unit: item.unit,
      active: item.active === 1,
      createApu: false,
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit || submittingRef.current) return;
    setFormError('');
    setFormSuccess('');

    if (!formData.name.trim()) {
      setFormError('El nombre de la partida es obligatorio.');
      return;
    }
    if (!formData.description.trim()) {
      setFormError('La descripción es obligatoria.');
      return;
    }
    if (!formData.unit.trim()) {
      setFormError('La unidad es obligatoria.');
      return;
    }

    submittingRef.current = true;
    try {
      await saveMutation.mutateAsync({
        code: editingItem ? formData.code.trim() : '',
        name: formData.name.trim(),
        description: formData.description.trim(),
        unit: formData.unit.trim(),
        active: formData.active,
        createApu: formData.createApu,
        iid: editingItem ? editingItem.id : undefined,
      });

      setFormSuccess(editingItem ? 'Partida actualizada con éxito.' : 'Partida creada con éxito.');
      toast.success(editingItem ? 'Partida actualizada.' : 'Partida creada. Se muestra primero cuando coincide con la búsqueda.', 'Partidas');
      setShowActive(formData.active);
      setIsModalOpen(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error al guardar la partida.');
    } finally {
      submittingRef.current = false;
    }
  };

  const handleLinkApu = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit) return;
    if (!selectedItemForApu || !selectedApuId) return;
    setLinkError('');

    if (!apuFactor || isNaN(Number(apuFactor)) || Number(apuFactor) <= 0) {
      setLinkError('El factor de rendimiento debe ser mayor a 0.');
      return;
    }

    try {
      await linkMutation.mutateAsync({
        iid: selectedItemForApu.id,
        aid: parseInt(selectedApuId, 10),
        factor: apuFactor,
      });
      setSelectedApuId('');
      setApuFactor('1.0');
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Error al vincular APU.');
    }
  };

  const handleUnlinkApu = async (aid: number) => {
    if (!canEdit) return;
    if (!selectedItemForApu) return;
    try {
      await unlinkMutation.mutateAsync({
        iid: selectedItemForApu.id,
        aid,
      });
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Error al desvincular APU.');
    }
  };

  const filteredItems = useMemo(() => {
    return (items ?? []).filter((i: Item) => {
      const term = search.toLowerCase();
      return Boolean(i.active) === showActive && (
        i.code.toLowerCase().includes(term) ||
        i.name.toLowerCase().includes(term) ||
        i.description.toLowerCase().includes(term)
      );
    }).sort((a, b) => b.id - a.id);
  }, [items, search, showActive]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-[var(--cx-ink)]">
            Partidas Constructivas
          </h2>
          <p className="mt-0.5 text-xs text-gray-400">
            Catálogo de actividades de obra, unidades de cubicación y enlace a rendimientos APU
          </p>
        </div>
        <RefreshCatalogButton queryKey={['items', 'item_apus', 'item_cost']} />
        {canEdit && <CatalogImport catalog="partidas" />}
        <button
          onClick={handleOpenCreate}
          disabled={!canEdit}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Plus className="h-4 w-4" />
          <span>Nueva Partida</span>
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">Error al cargar el catálogo de partidas.</span>
        </div>
      )}

      {/* Search Bar */}
      <GlassCard className="p-4">
        <div className="w-full sm:max-w-md">
          <SearchInput
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onClear={() => setSearch('')}
            placeholder="Buscar por código, nombre o descripción..."
          />
        </div>
      </GlassCard>

      <div className="flex gap-2" role="group" aria-label="Estado de partidas">
        {[true, false].map((active) => (
          <button key={String(active)} type="button" aria-pressed={showActive === active}
            onClick={() => setShowActive(active)}
            className={`rounded-lg border px-4 py-2 text-sm ${showActive === active ? 'border-red-500 text-[var(--cx-ink)]' : 'border-[var(--cx-line)] text-[var(--cx-muted)]'}`}>
            {active ? 'Activas' : 'Inactivas'}
          </button>
        ))}
      </div>

      {/* Items Table */}
      <GlassCard className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-gray-200 bg-gray-50/80 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
              <tr>
                <th className="px-4 py-3">Código</th>
                <th className="px-4 py-3">Nombre de la Partida</th>
                <th className="px-4 py-3">Descripción Técnica</th>
                <th className="px-4 py-3">Unidad</th>
                <th className="px-4 py-3 text-center">APU Vinculados</th>
                <th className="px-4 py-3 text-center">Estado</th>
                <th className="px-4 py-3 text-center">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200/70 dark:divide-white/5">
              {isLoading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-gray-400">
                    Cargando partidas...
                  </td>
                </tr>
              ) : error ? null : filteredItems.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-gray-400">
                    No se encontraron partidas {showActive ? 'activas' : 'inactivas'}.
                  </td>
                </tr>
              ) : (
                filteredItems.map((item: Item) => (
                  <tr key={item.id} className="transition-colors hover:bg-gray-50/60 dark:hover:bg-white/5">
                    <td className="px-4 py-3 font-mono font-bold text-red-600 dark:text-red-400">{item.code}</td>
                    <td className="px-4 py-3 font-medium text-gray-900 dark:text-gray-200">{item.name}</td>
                    <td
                      className="max-w-xs truncate px-4 py-3 text-gray-600 dark:text-gray-400"
                      title={item.description}
                    >
                      {item.description}
                    </td>
                    <td className="px-4 py-3 text-gray-600 dark:text-gray-400">{item.unit}</td>
                    <td className="px-4 py-3 text-center">
                      <span className="rounded-full border border-red-500/20 bg-red-600/15 px-2 py-0.5 font-mono text-[10px] text-red-700 dark:text-red-400">
                        {item.apu_count ?? 0} APU
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span
                        className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                          item.active
                            ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                            : 'border border-white/10 bg-gray-500/20 text-gray-400'
                        }`}
                      >
                        {item.active ? 'Activa' : 'Inactiva'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <div className="flex items-center justify-center gap-1.5">
                        <button
                          onClick={() => {
                            setSelectedItemForApu(item);
                            setLinkError('');
                          }}
                          className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-gray-200/80 bg-white/70 px-2.5 py-1 text-xs font-medium text-gray-700 transition-colors hover:bg-gray-100 dark:border-white/10 dark:bg-white/5 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
                          title="Ver y vincular APU"
                        >
                          <LinkIcon className="h-3.5 w-3.5 text-red-400" />
                          <span>Estructurar APU</span>
                        </button>
                        <button
                          onClick={() => handleOpenEdit(item)}
                          disabled={!canEdit}
                          className="rounded-lg p-1 text-gray-400 transition-colors hover:bg-white/10 hover:text-white"
                          title="Editar partida"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                        </button>
                        <RemoveCatalogButton catalog="items" id={item.id} name={item.name} disabled={!canEdit} />
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>

      {/* Modal Crear / Editar Partida */}
      {isModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card border-white/12 w-full max-w-md rounded-2xl border bg-slate-900/95 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-4">
              <h3 className="text-base font-bold text-white">
                {editingItem ? `Editar Partida: ${editingItem.code}` : 'Nueva Partida Constructiva'}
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
                void handleSubmit(e);
              }}
              className="space-y-4"
            >
              <fieldset disabled={!canEdit}>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <div className="mb-1 flex items-center justify-between">
                      <label
                        htmlFor="item-code"
                        className="block text-xs font-semibold uppercase tracking-wider text-gray-300"
                      >
                        Código
                      </label>
                      <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-400">
                        {editingItem ? 'Asignado' : 'Automático'}
                      </span>
                    </div>
                    <input
                      id="item-code"
                      type="text"
                      value={
                        editingItem
                          ? formData.code
                          : 'El código se generará automáticamente al guardar'
                      }
                      readOnly
                      disabled
                      className="w-full rounded-lg border border-white/10 bg-slate-900/60 px-3 py-2 font-mono text-sm text-gray-300 focus:outline-none cursor-not-allowed opacity-80"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="item-unit"
                      className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                    >
                      Unidad *
                    </label>
                    <input
                      id="item-unit"
                      type="text"
                      value={formData.unit}
                      onChange={(e) => setFormData({ ...formData, unit: e.target.value })}
                      placeholder="ej. m², m³, ml, gl"
                      className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                      required
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="item-name"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Nombre descriptivo de la Partida *
                  </label>
                  <input
                    id="item-name"
                    type="text"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="ej. Hormigón de Emplantillado e=5cm"
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <div>
                  <label
                    htmlFor="item-desc"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Especificaciones Técnicas / Descripción *
                  </label>
                  <textarea
                    id="item-desc"
                    value={formData.description}
                    onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                    placeholder="Detalles constructivos y alcance de la actividad..."
                    className="h-20 w-full resize-none rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                {!editingItem && (
                  <div className="flex items-center gap-2 pt-1">
                    <input
                      type="checkbox"
                      id="item-apu"
                      checked={formData.createApu}
                      onChange={(e) => setFormData({ ...formData, createApu: e.target.checked })}
                      className="h-4 w-4 rounded border-white/20 bg-slate-900 text-red-600 focus:ring-red-500"
                    />
                    <label htmlFor="item-apu" className="text-xs text-gray-300">
                      Generar APU base automático para esta partida
                    </label>
                  </div>
                )}

                <div className="flex justify-end gap-3 border-t border-white/10 pt-4">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    disabled={!canEdit || saveMutation.isPending}
                    className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                  >
                    {saveMutation.isPending
                      ? 'Guardando...'
                      : editingItem
                        ? 'Guardar Cambios'
                        : 'Crear Partida'}
                  </button>
                </div>
              </fieldset>
            </form>
          </div>
        </div>
      )}

      {/* Modal Estructuración de APU para la Partida */}
      {selectedItemForApu && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card border-white/12 flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border bg-slate-900/95 p-6 shadow-2xl">
            <div className="flex flex-shrink-0 items-center justify-between border-b border-white/10 pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded border border-red-500/30 bg-red-600/20 px-2 py-0.5 font-mono text-xs font-bold text-red-400">
                    {selectedItemForApu.code}
                  </span>
                  <h3 className="text-base font-bold text-white">{selectedItemForApu.name}</h3>
                </div>
                <p className="mt-1 text-xs text-gray-400">
                  Unidad:{' '}
                  <span className="font-semibold text-white">{selectedItemForApu.unit}</span>
                </p>
              </div>

              <div className="flex items-center gap-4">
                <div className="rounded-xl border border-white/10 bg-slate-950 px-3.5 py-1.5 text-right">
                  <span className="block text-[10px] font-semibold uppercase text-gray-400">
                    Costo Unitario Resultante
                  </span>
                  <span className="font-mono text-base font-bold tabular-nums text-emerald-400">
                    {formatMoney(itemCost)}
                  </span>
                </div>

                <button
                  onClick={() => setSelectedItemForApu(null)}
                  className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            {linkError && (
              <div className="mt-3 flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-2 text-xs text-red-300">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>{linkError}</span>
              </div>
            )}

            {/* Form Link APU with GlassSelect */}
            <form
              onSubmit={(e) => {
                void handleLinkApu(e);
              }}
              className="mt-4 flex flex-shrink-0 flex-wrap items-end gap-3 rounded-xl border border-white/10 bg-slate-950/60 p-4"
            >
              <fieldset disabled={!canEdit}>
                <div className="min-w-[240px] flex-1">
                  <GlassSelect
                    label="Vincular Análisis de Precios Unitarios (APU)"
                    options={apuOptions}
                    value={selectedApuId}
                    onValueChange={setSelectedApuId}
                    placeholder="Seleccionar APU del catálogo..."
                  />
                </div>

                <div className="w-28">
                  <label
                    htmlFor="item-apu-factor"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Factor
                  </label>
                  <input
                    id="item-apu-factor"
                    type="number"
                    step="0.000001"
                    min="0.000001"
                    value={apuFactor}
                    onChange={(e) => setApuFactor(e.target.value)}
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 font-mono text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <button
                  type="submit"
                  disabled={!canEdit || linkMutation.isPending || !selectedApuId}
                  className="flex items-center gap-1 rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                >
                  <LinkIcon className="h-4 w-4" />
                  <span>{linkMutation.isPending ? 'Vinculando...' : 'Vincular'}</span>
                </button>
              </fieldset>
            </form>

            {/* Linked APUs Table */}
            <div className="mt-4 flex flex-1 flex-col overflow-hidden rounded-xl border border-gray-200/80 bg-gray-50/50 dark:border-white/10 dark:bg-slate-900/40">
              <div className="flex-1 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/80 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                    <tr>
                      <th className="px-3 py-2.5">Código APU</th>
                      <th className="px-3 py-2.5">Nombre APU</th>
                      <th className="px-3 py-2.5">Unidad</th>
                      <th className="px-3 py-2.5 text-right">Factor</th>
                      <th className="px-3 py-2.5 text-center">Acción</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200/70 dark:divide-white/5">
                    {loadingLinkedApus ? (
                      <tr>
                        <td colSpan={5} className="p-8 text-center text-gray-400">
                          Cargando APU vinculados...
                        </td>
                      </tr>
                    ) : !linkedApus || linkedApus.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="p-8 text-center text-gray-400">
                          Esta partida no tiene APU vinculados actualmente.
                        </td>
                      </tr>
                    ) : (
                      linkedApus.map((linked) => {
                        const apuInfo = (allApus ?? []).find((a) => a.id === linked.aid);
                        return (
                          <tr key={linked.aid} className="transition-colors hover:bg-white/5">
                            <td className="px-3 py-2.5 font-mono font-semibold text-red-700 dark:text-red-400">
                              {apuInfo?.code || `APU-${linked.aid}`}
                            </td>
                            <td className="px-3 py-2.5 font-medium text-gray-900 dark:text-gray-200">
                              {apuInfo?.name || '-'}
                            </td>
                            <td className="px-3 py-2.5 text-gray-600 dark:text-gray-400">{apuInfo?.unit || '-'}</td>
                            <td className="px-3 py-2.5 text-right font-mono tabular-nums text-gray-900 dark:text-white">
                              {formatFactor(linked.factor)}
                            </td>
                            <td className="px-3 py-2.5 text-center">
                              <button
                                onClick={() => {
                                  void handleUnlinkApu(linked.aid);
                                }}
                                disabled={!canEdit || unlinkMutation.isPending}
                                className="rounded p-1 text-gray-400 transition-colors hover:bg-white/5 hover:text-red-400"
                                title="Desvincular APU"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="mt-4 flex flex-shrink-0 justify-end border-t border-white/10 pt-4">
              <button
                type="button"
                onClick={() => setSelectedItemForApu(null)}
                className="rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-gray-300 hover:bg-white/10 hover:text-white"
              >
                Cerrar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
