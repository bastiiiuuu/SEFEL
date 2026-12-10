import { useQuery } from '@tanstack/react-query';
import { APIError, getSystemMetrics } from '../services/api';
import { GlassCardContent } from '../components/ui/GlassCard';

const amount = new Intl.NumberFormat('es-CL');

export function SystemMetricsPanel() {
  const metrics = useQuery({
    queryKey: ['system-metrics'],
    queryFn: getSystemMetrics,
    staleTime: 30_000,
    refetchOnWindowFocus: 'always',
    refetchOnReconnect: 'always',
    refetchInterval: (query) =>
      query.state.error instanceof APIError && [401, 403].includes(query.state.error.status)
        ? false
        : 5_000,
    refetchIntervalInBackground: false,
  });
  const data = metrics.isSuccess ? metrics.data : undefined;

  return (
    <GlassCardContent>
      <section aria-label="Estado operativo" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-[var(--cx-ink)]">Estado operativo</h3>
          <button
            type="button"
            disabled={metrics.isFetching}
            onClick={() => void metrics.refetch()}
            className="rounded-lg border border-[var(--cx-line)] px-3 py-1.5 text-xs text-[var(--cx-ink)] disabled:opacity-50"
          >
            Actualizar estado operativo
          </button>
        </div>
        {metrics.isPending && <p role="status">Consultando métricas…</p>}
        {metrics.isError && (
          <p role="alert">
            {metrics.error instanceof APIError && metrics.error.status === 404
              ? 'El servidor aún no ofrece el monitoreo operativo.'
              : 'No se pudieron consultar las métricas.'}
          </p>
        )}
        {data && (
          <dl className="grid gap-4 text-sm text-[var(--cx-ink)] sm:grid-cols-2">
            <Metric
              title="API"
              value={data.service.status === 'available' ? data.service.version : 'No disponible'}
            />
            <Metric
              title="Base de datos"
              value={data.database.status === 'available' ? 'Disponible' : 'No disponible'}
            />
            {data.database.status === 'available' && (
              <>
                <Metric title="Cuentas" value={amount.format(data.database.users)} />
                <Metric
                  title="Cuentas bloqueadas"
                  value={amount.format(data.database.locked_accounts)}
                />
                <Metric
                  title="Solicitudes pendientes"
                  value={amount.format(data.database.pending_workers)}
                />
              </>
            )}
            {data.sessions.status === 'available' ? (
              <>
                <Metric
                  title="Sesiones activas"
                  value={amount.format(data.sessions.active_sessions)}
                />
                <Metric title="IP bloqueadas" value={amount.format(data.sessions.blocked_ips)} />
              </>
            ) : (
              <Metric title="Sesiones" value="No disponible" />
            )}
            <Metric
              title="Último respaldo visible"
              value={
                data.backup.status === 'available'
                  ? new Date(data.backup.modified_epoch * 1000).toLocaleString('es-CL')
                  : 'No disponible'
              }
            />
            {data.backup.status === 'available' && (
              <>
                <Metric
                  title="Archivo de checksum"
                  value={data.backup.sha256_present ? 'Presente' : 'Ausente'}
                />
                <p className="text-xs text-[var(--cx-muted)] sm:col-span-2">
                  La presencia del archivo no verifica su integridad, el alcance del respaldo ni su
                  restauración. Comprueba estos puntos antes de darlo por recuperable.
                </p>
              </>
            )}
            <Metric
              title="Recursos de la VPS"
              value={data.host_resources.reason || 'No disponible'}
            />
          </dl>
        )}
      </section>
    </GlassCardContent>
  );
}

function Metric({ title, value }: { title: string; value: string }) {
  return (
    <div className="rounded-xl border border-[var(--cx-line)] bg-[var(--cx-panel)] px-4 py-3">
      <dt className="text-xs text-[var(--cx-muted)]">{title}</dt>
      <dd className="mt-1 font-semibold">{value}</dd>
    </div>
  );
}
