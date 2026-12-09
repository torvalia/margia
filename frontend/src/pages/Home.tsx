import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtMXN, fmtDate, todayMX } from '../lib/format'
import StatusBadge from '../components/StatusBadge'
import SinDato from '../components/SinDato'

export default function Home() {
  const health = useFetch(() => api.health())
  const alerts = useFetch(() => api.alerts.get())
  const freshness = useFetch(() => api.meta.freshness())

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold">Centro de Mando</h1>
        <div className="flex gap-4 mt-1 text-sm text-gray-500 dark:text-gray-400">
          <span>Hoy: {todayMX()}</span>
          {freshness.data?.last_data_date && (
            <span>· Datos hasta: {fmtDate(freshness.data.last_data_date)}</span>
          )}
        </div>
      </div>

      {/* KPI strip */}
      {!health.loading && health.data && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: 'API', value: health.data.status === 'ok' ? '✓ En línea' : 'Error', tone: 'green' },
            { label: 'Versión', value: `v${health.data.version}` },
            { label: 'Base de datos', value: alerts.data?.db_available ? '✓ Conectada' : 'Sin conexión' },
            { label: 'Alertas activas', value: String(alerts.data?.alerts?.filter((a: any) => a.status === 'nueva').length ?? '—') },
          ].map(({ label, value }) => (
            <div key={label} className="card">
              <div className="data-label">{label}</div>
              <div className="text-lg font-semibold mt-1">{value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Alerts tray */}
      <div className="card">
        <h2 className="font-semibold mb-4">¿Qué pide atención hoy?</h2>

        {alerts.loading && <div className="text-sm text-gray-400">Cargando alertas…</div>}
        {alerts.error && <SinDato message={`Error al cargar alertas: ${alerts.error}`} />}

        {alerts.data?.alerts && (
          <div className="space-y-3">
            {alerts.data.alerts.map((alert: any) => (
              <div key={alert.id} className="flex items-start gap-4 p-3 rounded-lg border hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-medium text-sm">{alert.title}</span>
                    <StatusBadge status={alert.status} />
                    {alert.severity && (
                      <span className="text-xs px-2 py-0.5 rounded-full font-medium" style={{ backgroundColor: alert.severity_color + '20', color: alert.severity_color }}>
                        {alert.severity}
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-gray-600 dark:text-gray-400 mt-0.5">{alert.description}</p>
                  <div className="flex gap-3 mt-1 text-xs text-gray-400">
                    {alert.responsible && alert.responsible !== 'sin_dato' && <span>Responsable: {alert.responsible}</span>}
                    {alert.last_data && <span>Último dato: {fmtDate(alert.last_data)}</span>}
                    {alert.policy_ref && <span className="policy-cite">{alert.policy_ref}</span>}
                  </div>
                </div>
                {alert.impact_mxn > 0 && (
                  <div className="text-right flex-shrink-0">
                    <div className="text-sm font-semibold text-red-600 dark:text-red-400">{fmtMXN(alert.impact_mxn)}</div>
                    <div className="text-xs text-gray-400">en juego</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <p className="text-xs text-gray-400 dark:text-gray-600 italic">
        Solo lectura. Todas las acciones generan borradores para revisión humana. POL-FIN-004 v3.2.
      </p>
    </div>
  )
}
