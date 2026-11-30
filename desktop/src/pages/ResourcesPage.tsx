import { catalogCategoryColor } from '../components/charts/catalogColors';
import { useAuth } from '../hooks/useAuth';
import { formatResourcePrice } from '../utils/money';
import { Plus, Edit2, AlertCircle, CheckCircle2, X } from 'lucide-react';
import { useState, useMemo } from 'react';
import { Decimal } from 'decimal.js';
import { useResources, useSaveResource, useContacts, useSetSupplier } from '../hooks/useQueries';
import type { Resource } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard } from '../components/ui/GlassCard';

const categoryFilterOptions = [
  { value: 'Todas', label: 'Todas las categorías' },
  { value: 'Material', label: 'Materiales' },
  { value: 'Mano de obra', label: 'Mano de obra' },
  { value: 'Equipo', label: 'Equipos y Maquinaria' },
  { value: 'Herramienta', label: 'Herramientas menores' },
];

const formCategoryOptions = [
  { value: 'Material', label: 'Material' },
  { value: 'Mano de obra', label: 'Mano de obra' },
  { value: 'Equipo', label: 'Equipo' },
  { value: 'Herramienta', label: 'Herramienta' },
];

export function ResourcesPage() {
  const { permissions } = useAuth();
  const canEdit = permissions.catalog;
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('Todas');

  // Query
  const selectedCategory = category === 'Todas' ? undefined : category;
  const { data: resources, isLoading, error } = useResources(search || undefined, selectedCategory);
  const { data: suppliers } = useContacts('Proveedor');

  // Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingResource, setEditingResource] = useState<Resource | null>(null);
  const [formData, setFormData] = useState({
    code: '',
    name: '',
    category: 'Material',
    unit: 'un',
    price: '',
    active: true,
    supplierId: '',
  });
  const [formError, setFormError] = useState('');
  const [formSuccess, setFormSuccess] = useState('');

  const saveMutation = useSaveResource();
  const supplierMutation = useSetSupplier();

  const supplierOptions = useMemo(() => {
    return [
      { value: '', label: '-- Sin proveedor asignado --' },
      ...(suppliers ?? []).map((s) => ({
        value: String(s.id),
        label: `${s.code} · ${s.name}`,
        description: s.tax_id || undefined,
      })),
    ];
  }, [suppliers]);

  const handleOpenCreate = () => {
    if (!canEdit) return;
    setEditingResource(null);
    setFormData({
      code: '',
      name: '',
      category: 'Material',
      unit: 'un',
      price: '',
      active: true,
      supplierId: '',
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleOpenEdit = (r: Resource) => {
    if (!canEdit) return;
    setEditingResource(r);
    setFormData({
      code: r.code,
      name: r.name,
      category: r.category,
      unit: r.unit,
      price: r.price.toString(),
      active: r.active === 1,
      supplierId: r.supplier_id ? r.supplier_id.toString() : '',
    });
    setFormError('');
    setFormSuccess('');
    setIsModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit) return;
    setFormError('');
    setFormSuccess('');

    if (!formData.name.trim()) {
      setFormError('El nombre del recurso es obligatorio.');
      return;
    }
    if (!formData.unit.trim()) {
      setFormError('La unidad de medida es obligatoria.');
      return;
    }
    if (!formData.price || isNaN(Number(formData.price)) || Number(formData.price) < 0) {
      setFormError('Ingrese un precio válido mayor o igual a 0.');
      return;
    }

    try {
      const supplierIdNum = formData.supplierId ? parseInt(formData.supplierId, 10) : undefined;
      const rid = await saveMutation.mutateAsync({
        code: editingResource ? formData.code.trim() : '',
        name: formData.name.trim(),
        category: formData.category,
        unit: formData.unit.trim(),
        price: new Decimal(formData.price),
        active: formData.active,
        rid: editingResource ? editingResource.id : undefined,
        supplierId: supplierIdNum,
      });

      if (supplierIdNum && rid) {
        await supplierMutation.mutateAsync({ rid, cid: supplierIdNum });
      }

      setFormSuccess(
        editingResource ? 'Recurso modificado exitosamente.' : 'Recurso creado exitosamente.'
      );
      setTimeout(() => {
        setIsModalOpen(false);
      }, 700);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error al guardar el recurso.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-white">
            Catálogo de Recursos e Insumos
          </h2>
          <p className="mt-0.5 text-xs text-gray-400">
            Materiales, mano de obra especializada, equipos y herramientas para análisis de costos
          </p>
        </div>
        <button
          onClick={handleOpenCreate}
          disabled={!canEdit}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Plus className="h-4 w-4" />
          <span>Nuevo Recurso</span>
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <AlertCircle className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">
            Error al conectar con el catálogo de recursos.
          </span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <GlassCard className="p-4">
        <div className="flex flex-col gap-4 sm:flex-row">
          <div className="flex-1">
            <SearchInput
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onClear={() => setSearch('')}
              placeholder="Buscar por código o nombre de recurso..."
            />
          </div>
          <div className="w-full sm:w-64">
            <GlassSelect
              options={categoryFilterOptions}
              value={category}
              onValueChange={setCategory}
            />
          </div>
        </div>
      </GlassCard>

      {/* Resources Table */}
      <GlassCard className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-gray-200 bg-gray-50/80 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
              <tr>
                <th className="px-4 py-3">Código</th>
                <th className="px-4 py-3">Nombre del Insumo</th>
                <th className="px-4 py-3">Categoría</th>
                <th className="px-4 py-3">Unidad</th>
                <th className="px-4 py-3 text-right">Precio Unitario CLP</th>
                <th className="px-4 py-3">Proveedor Asignado</th>
                <th className="px-4 py-3 text-center">Estado</th>
                <th className="px-4 py-3 text-center">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-white/5">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-sm text-gray-500 dark:text-gray-400">
                    Cargando recursos...
                  </td>
                </tr>
              ) : !resources || resources.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-sm text-gray-500 dark:text-gray-400">
                    No se encontraron insumos registrados.
                  </td>
                </tr>
              ) : (
                resources.map((r: Resource) => (
                  <tr key={r.id} className="transition-colors hover:bg-gray-50/60 dark:hover:bg-white/5">
                    <td className="px-4 py-3 font-mono font-bold text-red-600 dark:text-red-400">{r.code}</td>
                    <td className="px-4 py-3 font-medium text-gray-900 dark:text-gray-200">{r.name}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-gray-200 bg-gray-100 px-2 py-0.5 text-[10px] text-gray-700 dark:border-white/10 dark:bg-white/5 dark:text-gray-300">
                        <span aria-hidden="true" className="h-2 w-2 rounded-full" style={{ backgroundColor: catalogCategoryColor(r.category) }} />
                        {r.category}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-600 dark:text-gray-400">{r.unit}</td>
                    <td className="px-4 py-3 whitespace-nowrap text-right font-bold tabular-nums text-gray-900 dark:text-white">
                      {formatResourcePrice(r.price)}
                    </td>
                    <td className="px-4 py-3 text-gray-600 dark:text-gray-400">
                      {suppliers?.find((s) => s.id === r.supplier_id)?.name || (
                        <span className="italic text-gray-400 dark:text-gray-500">Sin proveedor</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span
                        className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                          r.active
                            ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                            : 'border border-white/10 bg-gray-500/20 text-gray-400'
                        }`}
                      >
                        {r.active ? 'Activo' : 'Inactivo'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={() => handleOpenEdit(r)}
                        disabled={!canEdit}
                        className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-medium text-gray-300 transition-colors hover:bg-white/10 hover:text-white"
                        title="Editar insumo"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                        <span>Editar</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>

      {/* Modal Crear / Editar Recurso */}
      {isModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card border-white/12 w-full max-w-md rounded-2xl border bg-slate-900/95 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-4">
              <h3 className="text-base font-bold text-white">
                {editingResource
                  ? `Editar Recurso: ${editingResource.code}`
                  : 'Nuevo Recurso / Insumo'}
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
                        htmlFor="res-code"
                        className="block text-xs font-semibold uppercase tracking-wider text-gray-300"
                      >
                        Código
                      </label>
                      <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-400">
                        {editingResource ? 'Asignado' : 'Automático'}
                      </span>
                    </div>
                    <input
                      id="res-code"
                      type="text"
                      value={
                        editingResource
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
                      htmlFor="res-unit"
                      className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                    >
                      Unidad *
                    </label>
                    <input
                      id="res-unit"
                      type="text"
                      value={formData.unit}
                      onChange={(e) => setFormData({ ...formData, unit: e.target.value })}
                      placeholder="ej. kg, m, saco, un"
                      className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                      required
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="res-name"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Nombre descriptivo del Insumo *
                  </label>
                  <input
                    id="res-name"
                    type="text"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="ej. Cemento Especial Polpaico 25kg"
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <div>
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-300">
                    Categoría de Costo *
                  </span>
                  <GlassSelect
                    options={formCategoryOptions}
                    value={formData.category}
                    onValueChange={(val) => setFormData({ ...formData, category: val })}
                  />
                </div>

                <div>
                  <label
                    htmlFor="res-price"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-gray-300"
                  >
                    Precio Unitario CLP *
                  </label>
                  <input
                    id="res-price"
                    type="number"
                    step="0.01"
                    min="0"
                    value={formData.price}
                    onChange={(e) => setFormData({ ...formData, price: e.target.value })}
                    placeholder="ej. 4500"
                    className="w-full rounded-lg border border-white/10 bg-slate-900/80 px-3 py-2 font-mono text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500/50"
                    required
                  />
                </div>

                <div>
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-gray-300">
                    Proveedor Habitual (Opcional)
                  </span>
                  <GlassSelect
                    options={supplierOptions}
                    value={formData.supplierId}
                    onValueChange={(val) => setFormData({ ...formData, supplierId: val })}
                    placeholder="Seleccionar proveedor registrado..."
                  />
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <input
                    type="checkbox"
                    id="res-active"
                    checked={formData.active}
                    onChange={(e) => setFormData({ ...formData, active: e.target.checked })}
                    className="h-4 w-4 rounded border-white/20 bg-slate-900 text-red-600 focus:ring-red-500"
                  />
                  <label htmlFor="res-active" className="text-xs text-gray-300">
                    Recurso activo en catálogo
                  </label>
                </div>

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
                      : editingResource
                        ? 'Guardar Cambios'
                        : 'Crear Recurso'}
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
