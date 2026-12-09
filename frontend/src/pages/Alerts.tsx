import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtMXN, fmtDate } from '../lib/format'
import StatusBadge from '../components/StatusBadge'
import SinDato from '../components/SinDato'

const STATUS_OPTIONS = ['todas', 'nueva', 'en_revision', 'resuelta', 'descartada']

export default function Alerts() {
  const [filter, setFilter] = useState('todas')
  const { data, loading, error } = useFetch(() => api.alerts.get())

  const alerts = (data?.alerts ?? []).filter((a: any) => filter === 'todas' || a.status === filter)

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold">¿Qué pide atención hoy?</h1>
        <p className="text-sm text-gray-500 mt-1">Alertas ordenadas por impacto financiero.</p>
      </div>

      <div className="flex gap-2">
        {STATUS_OPTIONS.map(s => (
          <button key={s} onClick={() => setFilter(s)} className={filter === s ? 'btn-primary text-xs' : 'btn-secondary text-xs'}>
            {s.charAt(0).toUpperCase() + s.slice(1).replace('_', ' ')}
          </button>
        ))}
      </div>

      {loading && <div className="text-sm text-gray-400">Cargando alertas…</div>}
      {error && <SinDato message={error} />}
      {data?.error && <SinDato message={data.message ?? data.error} />}

      <div className="space-y-3">
        {alerts.map((alert: any) => (
          <div key={alert.id} className="card flex gap-4 items-start">
            <div className="flex-1 space-y-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-medium">{alert.title}</span>
                <StatusBadge status={alert.status} />
                {alert.severity && (
                  <span className="text-xs px-2 py-0.5 rounded-full font-medium" style={{ backgroundColor: alert.severity_color + '20', color: alert.severity_color }}>
                    {alert.severity}
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-600 dark:text-gray-400">{alert.description}</p>
              <div className="flex gap-3 text-xs text-gray-400 flex-wrap">
                {alert.responsible && alert.responsible !== 'sin_dato' && <span>Responsable: {alert.responsible}</span>}
                {alert.last_data && <span>Último dato: {fmtDate(alert.last_data)}</span>}
                {alert.policy_ref && <span className="policy-cite">{alert.policy_ref}</span>}
              </div>
            </div>
            {alert.impact_mxn > 0 && (
              <div className="text-right flex-shrink-0">
                <div className="text-sm font-bold text-red-600 dark:text-red-400">{fmtMXN(alert.impact_mxn)}</div>
                <div className="text-xs text-gray-400">en juego · MXN</div>
              </div>
            )}
          </div>
        ))}
        {alerts.length === 0 && !loading && <div className="text-sm text-gray-400">No hay alertas con el filtro seleccionado.</div>}
      </div>
    </div>
  )
}
