import { useMemo } from 'react';
import { useIsPresent } from 'motion/react';
import { useQuery } from '@tanstack/react-query';
import { APIError, getCostSummary } from '../services/api';
import { useDarkTheme } from '../stores/themeStore';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowUpRight, RefreshCw } from 'lucide-react';
import Decimal from 'decimal.js';
import { useActiveProjectFinancials, useBudgetSummaries, useProjects } from '../hooks/useQueries';
import { GlassChart } from '../components/charts/GlassChart';
import type { CostSummaryRow } from '../types/api';
import { formatMoney } from '../utils/money';

function consultationProblem(error: unknown) {
  if (!(error instanceof APIError)) return 'No se pudo completar la consulta.';
  if (error.code === 'CERTIFICATE') return 'No se pudo verificar la seguridad de la conexión HTTPS.';
  if (error.status === 0) return 'No se pudo conectar con el servidor.';
  if (error.status === 401) return 'La sesión necesita iniciarse nuevamente.';
  if (error.status === 403) return 'El servidor denegó el acceso a esta consulta.';
  if (error.status === 429) return 'Hay demasiados intentos. Espera un momento.';
  if (error.status === 503) return 'El servicio no está disponible temporalmente.';
  if (error.status >= 500) return 'El servidor no pudo completar la consulta.';
  return 'El servidor no aceptó la consulta.';
}

export function DashboardPage() {
  const isPresent = useIsPresent();
  const budgets = useBudgetSummaries();
  const projects = useProjects();
  const finances = useActiveProjectFinancials(isPresent);
  const rows = useMemo(
    () => [...(budgets.data ?? [])].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id),
    [budgets.data]
  );
  const issued = rows.filter((row) => row.status === 'Emitido');
  const drafts = rows.filter((row) => row.status === 'En elaboración');
  const sum = (entries: typeof rows) =>
    entries.reduce((total, row) => total.plus(row.total.toString()), new Decimal(0));
  const trend = useMemo(() => {
    const months = new Map<string, Decimal>();
    for (const row of rows) {
      if (!/^\d{4}-[01]\d-[0-3]\d/.test(row.date)) continue;
      const month = row.date.slice(0, 7);
      months.set(month, (months.get(month) ?? new Decimal(0)).plus(row.total.toString()));
    }
    return [...months.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [rows]);
  const axisColor = useDarkTheme() ? '#c5b3c6' : '#374151';
  const legacySummary = finances.error instanceof APIError && finances.error.status === 404;
  const active = (projects.data ?? []).filter(
    (project) => project.state === 'Proyecto Aprobado' || project.state === 'Proyecto en Ejecución'
  );
  const projectIds = active.map((project) => project.id).sort((a, b) => a - b);
  const perProject = useQuery({
    queryKey: ['atelier', 'cost-summary', projectIds],
    enabled: isPresent && legacySummary && projects.isSuccess,
    refetchInterval: (query) =>
      !isPresent || (query.state.error instanceof APIError && [401, 403].includes(query.state.error.status))
        ? false
        : 5_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: 'always',
    refetchOnReconnect: 'always',
    queryFn: async () => {
      const summaries: CostSummaryRow[] = [];
      for (const id of projectIds) summaries.push(...(await getCostSummary(id)));
      const total = (key: 'planned' | 'actual' | 'committed' | 'balance' | 'available') =>
        summaries.reduce((sum, row) => sum.plus(row[key].toString()), new Decimal(0));
      return {
        planned: total('planned'),
        actual: total('actual'),
        committed: total('committed'),
        balance: total('balance'),
        available: total('available'),
      };
    },
  });
  const data = finances.isError
    ? (legacySummary && !perProject.isError ? perProject.data : undefined)
    : finances.data ?? perProject.data;
  const failures = [
    budgets.isError && { label: 'Presupuestos', error: budgets.error },
    projects.isError && { label: 'Proyectos', error: projects.error },
    finances.isError && !legacySummary && { label: 'Finanzas de obras', error: finances.error },
    legacySummary && perProject.isError && { label: 'Finanzas de obras', error: perProject.error },
  ].filter((failure): failure is { label: string; error: Error } => Boolean(failure));
  const showMoney = (value: Decimal | string | undefined) =>
    value === undefined ? '—' : formatMoney(value);
  return (
    <div className="atelier-dashboard">
      <section className="atelier-hero">
        <div>
          <p className="atelier-kicker">Presupuestos y ejecución financiera</p>
          <h1>Control de obras</h1>
        </div>
        <div className="atelier-actions">
          <button
            onClick={() => {
              void budgets.refetch();
              void projects.refetch();
              void finances.refetch();
              if (legacySummary && projects.isSuccess) void perProject.refetch();
            }}
            aria-label="Actualizar"
            title="Actualizar"
          >
            <RefreshCw size={17} />
          </button>
          <Link to="/budgets">
            Ver presupuestos <ArrowUpRight size={16} />
          </Link>
        </div>
        <div className="atelier-metrics">
          <div>
            <span>Cartera cotizada</span>
            <strong>{budgets.data ? formatMoney(sum(rows)) : '—'}</strong>
            <small>{budgets.data ? `${rows.length} presupuestos` : 'Pendiente de consulta'}</small>
          </div>
          <div>
            <span>Emitido</span>
            <strong>{budgets.data ? formatMoney(sum(issued)) : '—'}</strong>
            <small>{issued.length} emitidos</small>
          </div>
          <div>
            <span>En elaboración</span>
            <strong>{budgets.data ? formatMoney(sum(drafts)) : '—'}</strong>
            <small>{drafts.length} borradores</small>
          </div>
        </div>
      </section>
      {failures.map(({ label, error }) => (
        <p role="status" className="atelier-warning" key={label}>
          <AlertCircle size={16} aria-hidden="true" />
          <span>{label}: {consultationProblem(error)} Usa «Actualizar» para volver a consultar.</span>
        </p>
      ))}
      <div className="atelier-overview">
        <section className="atelier-pane">
          <header>
            <h2>Cotizaciones por mes</h2>
            <span>CLP</span>
          </header>
          <GlassChart
            height={208}
            isEmpty={!trend.length}
            option={{
              grid: { left: 12, right: 18, top: 12, bottom: 8, containLabel: true },
              tooltip: { trigger: 'axis', valueFormatter: (value) => formatMoney(String(value)) },
              xAxis: {
                type: 'category',
                data: trend.map(([label]) => label),
                axisTick: { show: false },
                axisLabel: { color: axisColor },
              },
              yAxis: {
                type: 'value',
                splitNumber: 3,
                axisLabel: {
                  color: axisColor,
                  formatter: (value: number) => value.toLocaleString('es-CL'),
                },
                splitLine: { lineStyle: { opacity: 0.18 } },
              },
              series: [
                {
                  type: 'bar',
                  data: trend.map(([, value]) => value.toNumber()),
                  barMaxWidth: 56,
                  itemStyle: { color: '#ad5366', borderRadius: [6, 6, 0, 0] },
                },
              ],
            }}
          />
        </section>
        <section className="atelier-pane atelier-finances">
          <header>
            <h2>Finanzas de obras activas</h2>
            <Link to="/projects" aria-label="Abrir proyectos">
              <ArrowUpRight size={17} />
            </Link>
          </header>
          <dl>
            <div>
              <dt>Presupuesto destinado</dt>
              <dd>{showMoney(data?.planned)}</dd>
            </div>
            <div>
              <dt>Gasto real</dt>
              <dd>{showMoney(data?.actual)}</dd>
            </div>
            <div>
              <dt>Compromisos</dt>
              <dd>{showMoney(data?.committed)}</dd>
            </div>
            <div>
              <dt>Saldo actual</dt>
              <dd>{showMoney(data?.balance)}</dd>
            </div>
            <div>
              <dt>Saldo disponible</dt>
              <dd>{showMoney(data?.available)}</dd>
            </div>
          </dl>
        </section>
        <section className="atelier-pane atelier-recent">
          <header>
            <h2>Presupuestos recientes</h2>
            <Link to="/budgets">
              Ver listado <ArrowUpRight size={15} />
            </Link>
          </header>
          <div className="overflow-x-auto">
            <table>
              <thead>
                <tr>
                  <th>Obra</th>
                  <th>Fecha</th>
                  <th>Estado</th>
                  <th className="text-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {rows.slice(0, 5).map((row) => (
                  <tr key={row.id}>
                    <td>
                      <strong>{row.project}</strong>
                      <small>{row.code}</small>
                    </td>
                    <td>{row.date}</td>
                    <td>
                      <span className="atelier-state" data-issued={row.status === 'Emitido'}>
                        {row.status}
                      </span>
                    </td>
                    <td className="text-right">{formatMoney(row.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && (
            <p className="atelier-empty">
              {budgets.isPending
                ? 'Consultando presupuestos…'
                : budgets.isError
                  ? 'Presupuestos no disponibles'
                  : 'Todavía no hay presupuestos'}
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
