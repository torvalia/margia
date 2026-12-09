import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtDate, todayMX } from '../lib/format'
import SinDato from '../components/SinDato'

export default function Reports() {
  const reports = useFetch(() => api.chat.reports())
  const audit = useFetch(() => api.drafts.audit())

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold">Reportes</h1>
        <p className="text-sm text-gray-500 mt-1">Hoy: {todayMX()} · Reportes guardados desde el Chat de Datos.</p>
      </div>

      <div className="card">
        <h3 className="font-medium mb-3">Mis reportes</h3>
        {reports.loading && <div className="text-sm text-gray-400">Cargando…</div>}
        {reports.data?.reports?.length === 0 && (
          <SinDato message="No hay reportes guardados. Ve al Chat de Datos, haz una consulta y guárdala como reporte." />
        )}
        {reports.data?.reports?.map((r: any) => (
          <div key={r.id} className="border rounded-lg p-3 mb-2">
            <div className="font-medium text-sm">{r.name}</div>
            <div className="text-xs text-gray-400 mt-0.5">Pregunta: {r.question}</div>
            {r.sql && (
              <details className="mt-1 text-xs">
                <summary className="cursor-pointer text-gray-400">Ver SQL</summary>
                <pre className="mt-1 p-2 bg-gray-100 dark:bg-gray-800 rounded overflow-x-auto">{r.sql}</pre>
              </details>
            )}
            {r.data?.length > 0 && (
              <div className="mt-2 overflow-x-auto">
                <table className="text-xs w-full">
                  <thead><tr className="border-b text-gray-500">{Object.keys(r.data[0]).map((k: string) => <th key={k} className="pb-1 pr-3 text-left">{k}</th>)}</tr></thead>
                  <tbody>{r.data.slice(0, 5).map((row: any, i: number) => (
                    <tr key={i} className="border-b last:border-0">{Object.values(row).map((v: any, j: number) => <td key={j} className="py-1 pr-3">{String(v ?? '—')}</td>)}</tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="card">
        <h3 className="font-medium mb-3">Bitácora de aprobaciones</h3>
        {audit.loading && <div className="text-sm text-gray-400">Cargando…</div>}
        {audit.data?.log?.length === 0 && <SinDato message="Sin acciones registradas aún." />}
        {audit.data?.log?.map((e: any, i: number) => (
          <div key={i} className="text-xs border-b py-1.5 flex gap-3">
            <span className="text-gray-400 w-32 flex-shrink-0">{fmtDate(e.at)}</span>
            <span className="font-medium">{e.action}</span>
            <span className="text-gray-500">{e.draft_title}</span>
            <span className="text-gray-400">— {e.actor} ({e.role})</span>
          </div>
        ))}
      </div>
    </div>
  )
}
