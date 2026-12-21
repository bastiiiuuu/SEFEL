import { formatMoney, formatResourcePrice, formatUnitCost, formatCubication } from '../utils/money';
import { Download, AlertCircle } from 'lucide-react';
import { useState, useMemo } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import type { EChartsOption } from 'echarts';
import { exportFile } from '../services/fileExport';
import type { NativeExportResult } from '../services/fileExport';
import { ExportConfirmationDialog } from '../components/ui/ExportConfirmationDialog';
import { useToast } from '../hooks/useToast';
import {
  useResources,
  useItems,
  useAPUs,
  useAPUBreakdown,
  useBudgetSummaries,
  useBudgetLines,
} from '../hooks/useQueries';
import type { Resource, Item, APU, APUComponent, BudgetSummary, BudgetLine } from '../types/api';
import { GlassSelect } from '../components/ui/GlassSelect';
import { GlassCard, GlassCardHeader, GlassCardContent } from '../components/ui/GlassCard';
import { GlassChart } from '../components/charts/GlassChart';
import { catalogCategoryColor } from '../components/charts/catalogColors';
import { useDarkTheme } from '../stores/themeStore';

const reportOptions = [
  {
    value: 'resources',
    label: '1. Catálogo de Recursos e Insumos',
    description: 'Inventario de materiales, mano de obra y equipos',
  },
  {
    value: 'items',
    label: '2. Catálogo de Partidas Constructivas',
    description: 'Partidas con asignación de APU y unidades',
  },
  {
    value: 'apu',
    label: '3. Composición y Rendimientos de APU',
    description: 'Desglose analítico de costo unitario por rubro',
  },
  {
    value: 'budget-detail',
    label: '4. Presupuesto Detallado y Cubicaciones',
    description: 'Cubicación completa por partida y subtotales',
  },
  {
    value: 'budget-summary',
    label: '5. Resumen Ejecutivo de Presupuestos',
    description: 'Comparativa de estado, montos y clientes',
  },
];

function escapeCsv(val: unknown): string {
  if (val === undefined || val === null) return '""';
  const text = String(val).replace(/"/g, '""');
  return `"${text}"`;
}

export function ReportsPage() {
  const queryClient = useQueryClient();
  const [selectedReport, setSelectedReport] = useState('resources');
  const [selectedBudgetId, setSelectedBudgetId] = useState<string>('');
  const [selectedApuId, setSelectedApuId] = useState<string>('');
  const [exportError, setExportError] = useState('');
  const [exportResult, setExportResult] = useState<NativeExportResult | null>(null);
  const [isExportDialogOpen, setIsExportDialogOpen] = useState(false);
  const toast = useToast();

  // Queries
  const resourcesQuery = useResources();
  const { data: resources, isLoading: loadingResources } = resourcesQuery;
  const itemsQuery = useItems();
  const { data: items, isLoading: loadingItems } = itemsQuery;
  const apusQuery = useAPUs();
  const { data: apus } = apusQuery;
  const budgetsQuery = useBudgetSummaries();
  const { data: budgets, isLoading: loadingBudgets } = budgetsQuery;

  const currentApuId = selectedApuId ? parseInt(selectedApuId, 10) : 0;
  const apuComponentsQuery = useAPUBreakdown(currentApuId);
  const { data: apuComponents, isLoading: loadingApuComponents } = apuComponentsQuery;

  const currentBudgetId = selectedBudgetId ? parseInt(selectedBudgetId, 10) : 0;
  const budgetLinesQuery = useBudgetLines(currentBudgetId, selectedReport === 'budget-detail');
  const budgetLines = budgetLinesQuery.data?.lines ?? [];
  const loadingBudgetLines = budgetLinesQuery.isLoading;

  const reportQuery = {
    resources: resourcesQuery,
    items: itemsQuery,
    apu: apuComponentsQuery,
    'budget-detail': budgetLinesQuery,
    'budget-summary': budgetsQuery,
  }[selectedReport];
  const exportReady =
    reportQuery?.isSuccess &&
    !reportQuery.isFetching &&
    (selectedReport !== 'apu' || (apusQuery.isSuccess && !apusQuery.isFetching)) &&
    (selectedReport !== 'budget-detail' || (budgetsQuery.isSuccess && !budgetsQuery.isFetching));

  // Budget options for GlassSelect
  const budgetOptions = useMemo(() => {
    return (budgets ?? []).map((b: BudgetSummary) => ({
      value: String(b.id),
      label: `${b.code} · ${b.project}`,
      description: `${b.client} — ${b.status} (${formatMoney(b.total)})`,
    }));
  }, [budgets]);

  // APU options for GlassSelect
  const apuOptions = useMemo(() => {
    return (apus ?? []).map((a: APU) => ({
      value: String(a.id),
      label: `${a.code} · ${a.name}`,
      description: `Unidad: ${a.unit}`,
    }));
  }, [apus]);

  // Chart options depending on active report
  const isDark = useDarkTheme();
  const chartText = isDark ? '#c1c5cc' : '#48515d';
  const reportChartOption = useMemo<EChartsOption>(() => {
    if (selectedReport === 'resources') {
      const catCount: Record<string, number> = {};
      (resources ?? []).forEach((r) => {
        catCount[r.category] = (catCount[r.category] || 0) + 1;
      });
      const data = Object.entries(catCount).map(([name, value]) => ({
        name,
        value,
        itemStyle: { color: catalogCategoryColor(name) },
      }));
      if (!data.length) return {};
      return {
        tooltip: { trigger: 'item' },
        legend: { type: 'scroll', bottom: 0, textStyle: { color: chartText } },
        series: [
          {
            type: 'pie',
            radius: ['40%', '70%'],
            center: ['50%', '45%'],
            itemStyle: { borderRadius: 4 },
            label: { show: false },
            labelLine: { show: false },
            stillShowZeroSum: false,
            data,
          },
        ],
      };
    } else if (selectedReport === 'items') {
      const counts = { Activas: 0, Inactivas: 0 };
      (items ?? []).forEach((item) => { counts[item.active ? 'Activas' : 'Inactivas'] += 1; });
      const data = Object.entries(counts).filter(([, value]) => value > 0).map(([name, value]) => ({ name, value }));
      if (!data.length) return {};
      return {
        tooltip: { trigger: 'item' },
        legend: { bottom: 0, textStyle: { color: chartText } },
        series: [{ type: 'pie', radius: ['40%', '70%'], center: ['50%', '45%'], label: { show: false }, data }],
      };
    } else if (selectedReport === 'budget-detail') {
      const lines = budgetLinesQuery.data?.lines ?? [];
      const data = lines.map((line) => ({
        name: `${line.code} · ${line.name}`,
        value: Number(line.subtotal),
        subtotal: line.subtotal,
      })).filter((line) => Number.isFinite(line.value) && line.value > 0);
      if (!data.length) return {};
      return {
        tooltip: {
          trigger: 'item',
          renderMode: 'richText',
          formatter: (params: unknown) => {
            const { dataIndex } = params as { dataIndex: number };
            return `${data[dataIndex].name}\n${formatMoney(data[dataIndex].subtotal)}`;
          },
        },
        legend: { type: 'scroll', bottom: 0, textStyle: { color: chartText, fontSize: 10, width: 130, overflow: 'truncate' } },
        series: [{ type: 'pie', radius: ['40%', '70%'], center: ['50%', '45%'], label: { show: false }, data }],
      };
    } else if (selectedReport === 'budget-summary') {
      const topBudgets = [...(budgets ?? [])].slice(0, 6);
      if (!topBudgets.length) return {};
      const compactAmount = new Intl.NumberFormat('es-CL', {
        notation: 'compact',
        maximumFractionDigits: 2,
      });
      return {
        tooltip: {
          trigger: 'item',
          renderMode: 'richText',
          formatter: (params: unknown) => {
            const { dataIndex } = params as { dataIndex: number };
            const budget = topBudgets[dataIndex];
            return `${budget.code}\n${formatMoney(budget.total)}`;
          },
        },
        grid: { left: '3%', right: '4%', bottom: '5%', top: '10%', containLabel: true },
        xAxis: {
          type: 'category',
          data: topBudgets.map((b) => b.code),
          axisLabel: { color: chartText, fontSize: 10 },
        },
        yAxis: {
          type: 'value',
          axisLabel: {
            color: chartText,
            fontSize: 10,
            formatter: (v: number) => `$ ${compactAmount.format(v)}`,
          },
          splitLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.12)' : 'rgba(32,36,42,0.12)' } },
        },
        series: [
          {
            type: 'bar',
            data: topBudgets.map((b) => Number(b.total) || 0),
            itemStyle: {
              color: {
                type: 'linear',
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  { offset: 0, color: '#DC2626' },
                  { offset: 1, color: '#991B1B' },
                ],
              },
              borderRadius: [4, 4, 0, 0],
            },
          },
        ],
      };
    } else if (selectedReport === 'apu' && apuComponents) {
      const data = apuComponents.map((c) => ({
        name: c.name,
        value: Number(c.partial) || 0,
        itemStyle: { color: catalogCategoryColor(c.category) },
      }));
      if (!data.some((item) => item.value !== 0)) return {};
      return {
        tooltip: {
          trigger: 'item',
          renderMode: 'richText',
          formatter: (params: unknown) => {
            const { dataIndex } = params as { dataIndex: number };
            const component = apuComponents[dataIndex];
            return `${component.name}\n${formatUnitCost(component.partial)}`;
          },
        },
        legend: {
          type: 'scroll',
          bottom: 0,
          textStyle: { color: chartText, fontSize: 10, width: 130, overflow: 'truncate' },
        },
        series: [
          {
            type: 'pie',
            radius: ['40%', '70%'],
            center: ['50%', '45%'],
            itemStyle: { borderRadius: 4 },
            label: { show: false },
            labelLine: { show: false },
            stillShowZeroSum: false,
            data,
          },
        ],
      };
    }
    return {};
  }, [selectedReport, resources, items, budgets, budgetLinesQuery.data, apuComponents, chartText, isDark]);

  const handleExportCsv = async () => {
    setExportError('');
    if (!exportReady) {
      setExportError('Espere a que el informe termine de cargar correctamente.');
      return;
    }
    let filename = `Reporte_${selectedReport}_${new Date().toISOString().split('T')[0]}.csv`;
    const rows: string[][] = [];

    try {
      if (selectedReport === 'resources') {
        filename = `Catalogo_Recursos_${new Date().toISOString().split('T')[0]}.csv`;
        rows.push([
          'Código',
          'Nombre Recurso',
          'Categoría',
          'Unidad',
          'Precio Unitario CLP',
          'Estado',
        ]);
        (resources ?? []).forEach((r: Resource) => {
          rows.push([
            r.code,
            r.name,
            r.category,
            r.unit,
            r.price.toString(),
            r.active ? 'Activo' : 'Inactivo',
          ]);
        });
      } else if (selectedReport === 'items') {
        filename = `Catalogo_Partidas_${new Date().toISOString().split('T')[0]}.csv`;
        rows.push(['Código', 'Nombre Partida', 'Descripción', 'Unidad', 'APU Asociados', 'Estado']);
        (items ?? []).forEach((i: Item) => {
          rows.push([
            i.code,
            i.name,
            i.description,
            i.unit,
            (i.apu_count ?? 0).toString(),
            i.active ? 'Activo' : 'Inactivo',
          ]);
        });
      } else if (selectedReport === 'apu') {
        if (!selectedApuId) {
          setExportError('Seleccione un APU para exportar su composición.');
          return;
        }
        const apu = apus?.find((a) => a.id.toString() === selectedApuId);
        filename = `APU_${apu?.code || selectedApuId}_${new Date().toISOString().split('T')[0]}.csv`;
        rows.push([
          'Código APU',
          'Nombre APU',
          'Código Insumo',
          'Nombre Insumo',
          'Categoría',
          'Unidad',
          'Rendimiento',
          'Precio CLP',
          'Parcial CLP',
        ]);
        (apuComponents ?? []).forEach((c: APUComponent) => {
          rows.push([
            apu?.code || '',
            apu?.name || '',
            c.code,
            c.name,
            c.category,
            c.unit,
            c.consumption?.toString() || '0',
            c.price.toString(),
            c.partial.toString(),
          ]);
        });
      } else if (selectedReport === 'budget-detail') {
        if (!selectedBudgetId) {
          setExportError('Seleccione un presupuesto para exportar su detalle.');
          return;
        }
        const bg = budgets?.find((b) => b.id.toString() === selectedBudgetId);
        filename = `Presupuesto_${bg?.code || selectedBudgetId}_${new Date().toISOString().split('T')[0]}.csv`;
        rows.push([
          'Código Presupuesto',
          'Proyecto',
          'Cliente',
          'Fecha',
          'Código Partida',
          'Nombre Partida',
          'Unidad',
          'Cubicación',
          'Precio Unitario CLP',
          'Subtotal CLP',
        ]);
        (budgetLines ?? []).forEach((l: BudgetLine) => {
          rows.push([
            bg?.code || '',
            bg?.project || '',
            bg?.client || '',
            bg?.date || '',
            l.code,
            l.name,
            l.unit,
            l.quantity?.toString() || '0',
            l.unit_price.toString(),
            l.subtotal.toString(),
          ]);
        });
      } else if (selectedReport === 'budget-summary') {
        filename = `Resumen_Presupuestos_${new Date().toISOString().split('T')[0]}.csv`;
        rows.push(['Código', 'Fecha', 'Proyecto', 'Cliente', 'Estado', 'Total CLP']);
        (budgets ?? []).forEach((b: BudgetSummary) => {
          rows.push([b.code, b.date, b.project, b.client, b.status, b.total?.toString() || '0']);
        });
      }

      if (rows.length <= 1) {
        setExportError('No hay datos disponibles para exportar.');
        return;
      }

      const csvContent = '\uFEFF' + rows.map((r) => r.map(escapeCsv).join(',')).join('\r\n');
      const res = await exportFile(filename, csvContent, 'text/csv;charset=utf-8;');
      if (res.cancelled) {
        toast.info('Exportación cancelada.', 'Reportes CSV');
        return;
      }
      setExportResult(res);
      setIsExportDialogOpen(true);
      toast.success(`Archivo "${filename}" exportado exitosamente.`, 'Reportes CSV');
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Error al exportar CSV.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-gray-900 dark:text-white">
            Reportes y Estadísticas Oficiales
          </h2>
          <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
            Generación de los 5 informes canónicos, visualizaciones interactivas y exportación de
            datos
          </p>
        </div>
        <button type="button" onClick={() => { void queryClient.invalidateQueries(); }} className="rounded-lg border border-[var(--cx-line)] px-4 py-2 text-sm">Actualizar datos</button>
        <button
          onClick={() => {
            void handleExportCsv();
          }}
          disabled={!exportReady}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Download className="h-4 w-4" />
          <span>Exportar Datos CSV</span>
        </button>
      </div>

      {exportError && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300 backdrop-blur-md">
          <AlertCircle className="h-4 w-4 flex-shrink-0" />
          <span>{exportError}</span>
        </div>
      )}

      {/* Report Selector Controls */}
      <GlassCard className="p-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <GlassSelect
              label="Seleccione el Informe a Consultar"
              options={reportOptions}
              value={selectedReport}
              onValueChange={setSelectedReport}
            />
          </div>

          {selectedReport === 'apu' && (
            <div>
              <GlassSelect
                label="Seleccionar APU Específico"
                options={apuOptions}
                value={selectedApuId}
                onValueChange={setSelectedApuId}
                placeholder="Elegir APU del catálogo..."
              />
            </div>
          )}

          {selectedReport === 'budget-detail' && (
            <div>
              <GlassSelect
                label="Seleccionar Presupuesto"
                options={budgetOptions}
                value={selectedBudgetId}
                onValueChange={setSelectedBudgetId}
                placeholder="Elegir presupuesto registrado..."
              />
            </div>
          )}
        </div>
      </GlassCard>

      {/* Visual Chart + Table Preview Grid */}
      <div className="atelier-report">
        {/* Interactive ECharts Chart (1 col) */}
        <div className="lg:col-span-1">
          <GlassCard className="h-full">
            <GlassCardHeader
              title="Distribución Gráfica"
              subtitle="Resumen analítico del reporte activo"
            />
            <GlassCardContent>
              <GlassChart
                key={selectedReport}
                option={reportChartOption}
                height={300}
                loading={selectedReport === 'items' ? loadingItems : selectedReport === 'apu' && currentApuId > 0 ? loadingApuComponents : selectedReport === 'resources' ? loadingResources : selectedReport === 'budget-summary' ? loadingBudgets : false}
                isEmpty={Object.keys(reportChartOption).length === 0}
              />
            </GlassCardContent>
          </GlassCard>
        </div>

        {/* Live Data Preview Table (2 cols) */}
        <div className="lg:col-span-2">
          <GlassCard className="flex h-full flex-col">
            <GlassCardHeader
              title="Registros del informe"
              subtitle="Estructura oficial para auditoría y exportación"
            />
            <GlassCardContent className="flex flex-1 flex-col overflow-hidden p-0">
              <div className="max-h-[58vh] flex-1 overflow-auto">
                {/* 1. Resources Report */}
                {selectedReport === 'resources' && (
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                      <tr>
                        <th className="px-3 py-2.5">Código</th>
                        <th className="px-3 py-2.5">Recurso</th>
                        <th className="px-3 py-2.5">Categoría</th>
                        <th className="px-3 py-2.5">Unidad</th>
                        <th className="px-3 py-2.5 text-right">Precio Unitario</th>
                        <th className="px-3 py-2.5 text-center">Estado</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                      {loadingResources ? (
                        <tr>
                          <td colSpan={6} className="p-8 text-center text-gray-400">
                            Cargando recursos...
                          </td>
                        </tr>
                      ) : (
                        (resources ?? []).map((r) => (
                          <tr key={r.id} className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5">
                            <td className="px-3 py-2 font-mono font-semibold text-red-600 dark:text-red-400">
                              {r.code}
                            </td>
                            <td className="px-3 py-2 font-medium text-gray-900 dark:text-gray-200">{r.name}</td>
                            <td className="px-3 py-2 text-gray-600 dark:text-gray-400">{r.category}</td>
                            <td className="px-3 py-2 text-gray-600 dark:text-gray-400">{r.unit}</td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-gray-900 dark:text-white">
                              {formatResourcePrice(r.price)}
                            </td>
                            <td className="px-3 py-2 text-center">
                              <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] text-emerald-400">
                                {r.active ? 'Activo' : 'Inactivo'}
                              </span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                )}

                {/* 2. Items Report */}
                {selectedReport === 'items' && (
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                      <tr>
                        <th className="px-3 py-2.5">Código</th>
                        <th className="px-3 py-2.5">Partida</th>
                        <th className="px-3 py-2.5">Unidad</th>
                        <th className="px-3 py-2.5 text-center">APU Vinculados</th>
                        <th className="px-3 py-2.5 text-center">Estado</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                      {loadingItems ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-gray-400">
                            Cargando partidas...
                          </td>
                        </tr>
                      ) : (
                        (items ?? []).map((i) => (
                          <tr key={i.id} className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5">
                            <td className="px-3 py-2 font-mono font-semibold text-red-600 dark:text-red-400">
                              {i.code}
                            </td>
                            <td className="px-3 py-2 font-medium text-gray-900 dark:text-gray-200">{i.name}</td>
                            <td className="px-3 py-2 text-gray-500 dark:text-gray-400">{i.unit}</td>
                            <td className="px-3 py-2 text-center font-mono text-gray-900 dark:text-white">
                              {i.apu_count ?? 0}
                            </td>
                            <td className="px-3 py-2 text-center">
                              <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] text-emerald-700 dark:text-emerald-400">
                                {i.active ? 'Activa' : 'Inactiva'}
                              </span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                )}

                {/* 3. APU Breakdown Report */}
                {selectedReport === 'apu' && (
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                      <tr>
                        <th className="px-3 py-2.5">Insumo</th>
                        <th className="px-3 py-2.5">Categoría</th>
                        <th className="px-3 py-2.5 text-right">Rendimiento</th>
                        <th className="px-3 py-2.5 text-right">Precio Unit.</th>
                        <th className="px-3 py-2.5 text-right">Parcial CLP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                      {loadingApuComponents ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-gray-400">
                            Cargando componentes...
                          </td>
                        </tr>
                      ) : !apuComponents || apuComponents.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-gray-400">
                            Seleccione un APU para ver su desglose.
                          </td>
                        </tr>
                      ) : (
                        apuComponents.map((c) => (
                          <tr key={c.id || c.code} className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5">
                            <td className="px-3 py-2 font-medium text-gray-900 dark:text-gray-200">{c.name}</td>
                            <td className="px-3 py-2 text-gray-500 dark:text-gray-400">{c.category}</td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-gray-900 dark:text-white">
                              {c.consumption?.toString()}
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-gray-700 dark:text-gray-300">
                              {formatResourcePrice(c.price)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-bold tabular-nums text-gray-900 dark:text-white">
                              {formatUnitCost(c.partial)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                )}

                {/* 4. Budget Detail Report */}
                {selectedReport === 'budget-detail' && (
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                      <tr>
                        <th className="px-3 py-2.5">Partida</th>
                        <th className="px-3 py-2.5">Unidad</th>
                        <th className="px-3 py-2.5 text-right">Cubicación</th>
                        <th className="px-3 py-2.5 text-right">Precio Unit.</th>
                        <th className="px-3 py-2.5 text-right">Subtotal CLP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                      {loadingBudgetLines ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-gray-400">
                            Cargando partidas...
                          </td>
                        </tr>
                      ) : !budgetLines || budgetLines.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-gray-400">
                            Seleccione un presupuesto.
                          </td>
                        </tr>
                      ) : (
                        budgetLines.map((l) => (
                          <tr key={l.id} className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5">
                            <td className="px-3 py-2 font-medium text-gray-900 dark:text-gray-200">{l.name}</td>
                            <td className="px-3 py-2 text-gray-500 dark:text-gray-400">{l.unit}</td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-gray-900 dark:text-white">
                              {formatCubication(l.quantity)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-gray-700 dark:text-gray-300">
                              {formatUnitCost(l.unit_price)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-bold tabular-nums text-gray-900 dark:text-white">
                              {formatMoney(l.subtotal)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                )}

                {/* 5. Budget Summary Report */}
                {selectedReport === 'budget-summary' && (
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-gray-200 bg-gray-50/90 text-[11px] font-semibold uppercase tracking-wider text-gray-600 dark:border-white/10 dark:bg-slate-950/80 dark:text-gray-400">
                      <tr>
                        <th className="px-3 py-2.5">Código</th>
                        <th className="px-3 py-2.5">Fecha</th>
                        <th className="px-3 py-2.5">Proyecto</th>
                        <th className="px-3 py-2.5">Cliente</th>
                        <th className="px-3 py-2.5">Estado</th>
                        <th className="px-3 py-2.5 text-right">Total CLP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200/80 text-xs dark:divide-white/5">
                      {loadingBudgets ? (
                        <tr>
                          <td colSpan={6} className="p-8 text-center text-gray-400">
                            Cargando presupuestos...
                          </td>
                        </tr>
                      ) : (
                        (budgets ?? []).map((b) => (
                          <tr key={b.code} className="transition-colors hover:bg-gray-100/60 dark:hover:bg-white/5">
                            <td className="px-3 py-2 font-mono font-semibold text-red-600 dark:text-red-400">
                              {b.code}
                            </td>
                            <td className="px-3 py-2 font-mono text-gray-500 dark:text-gray-400">{b.date}</td>
                            <td className="px-3 py-2 font-semibold text-gray-900 dark:text-gray-200">{b.project}</td>
                            <td className="px-3 py-2 text-gray-500 dark:text-gray-400">{b.client}</td>
                            <td className="px-3 py-2">
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] ${b.status === 'Emitido' ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-400' : 'bg-amber-500/20 text-amber-700 dark:text-amber-400'}`}
                              >
                                {b.status}
                              </span>
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-bold tabular-nums text-gray-900 dark:text-white">
                              {formatMoney(b.total)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                )}
              </div>
            </GlassCardContent>
          </GlassCard>
        </div>
      </div>

      {/* Export Confirmation Dialog */}
      <ExportConfirmationDialog
        isOpen={isExportDialogOpen}
        onClose={() => setIsExportDialogOpen(false)}
        result={exportResult}
        title="Reporte Canónico Exportado"
      />
    </div>
  );
}
