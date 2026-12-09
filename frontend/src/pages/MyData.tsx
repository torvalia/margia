import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtDate, todayMX } from '../lib/format'
import SinDato from '../components/SinDato'

export default function MyData() {
  const { data, loading, error } = useFetch(() => api.meta.tables())

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold">Mis Datos</h1>
        <p className="text-sm text-gray-500 mt-1">Hoy: {todayMX()} · Tablas disponibles en la base de datos conectada.</p>
      </div>

      <div className="card flex gap-4">
        <div>
          <div className="data-label">Base de datos</div>
          <div className="font-semibold mt-0.5">{data?.db_available ? '✓ Conectada' : 'Sin conexión'}</div>
        </div>
        {data?.tables && (
          <div>
            <div className="data-label">Tablas</div>
            <div className="font-semibold mt-0.5">{data.tables.length}</div>
          </div>
        )}
      </div>

      {loading && <div className="text-sm text-gray-400">Introspectando base de datos…</div>}
      {error && <SinDato message={error} />}
      {data?.error && !data.tables && <SinDato message={data.message ?? data.error} />}

      {data?.tables && (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="pb-2 pr-4">Tabla</th>
                <th className="pb-2 pr-4">Filas (estimado)</th>
                <th className="pb-2 pr-4">Columna de fecha</th>
                <th className="pb-2">Último dato</th>
              </tr>
            </thead>
            <tbody>
              {data.tables.map((t: any) => (
                <tr key={t.table} className="border-b last:border-0 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="py-2 pr-4 font-mono text-xs font-semibold">{t.table}</td>
                  <td className="py-2 pr-4 tabular-nums">{t.row_count != null ? t.row_count.toLocaleString('es-MX') : <span className="sin-dato">Sin dato</span>}</td>
                  <td className="py-2 pr-4 font-mono text-xs text-gray-500">{t.date_column ?? <span className="sin-dato">—</span>}</td>
                  <td className="py-2 text-gray-500">{t.last_date ? fmtDate(t.last_date) : <span className="sin-dato">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="text-xs text-gray-400 italic">
        Solo lectura. El conteo de filas es estimado (pg_stat_user_tables). Las fechas se calculan desde los datos, no desde hoy.
      </p>
    </div>
  )
}
