import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtMXN, fmtPct, fmtDate } from '../lib/format'
import SinDato from '../components/SinDato'
import DataLineage from '../components/DataLineage'
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts'

const ENTITIES = [
  { value: 'vendor', label: 'Vendedor' },
  { value: 'customer', label: 'Cliente' },
  { value: 'category', label: 'Categoría' },
  { value: 'branch', label: 'Sucursal' },
  { value: 'product', label: 'Producto' },
  { value: 'supplier', label: 'Proveedor' },
]

const MARGIN_FLOOR = 18

export default function Trends() {
  const [entity, setEntity] = useState('vendor')
  const [selected, setSelected] = useState<string | null>(null)

  const summary = useFetch(() => api.margins.summary(entity), [entity])
  const trend = useFetch(
    () => selected ? api.margins.trend(entity, selected) : Promise.resolve(null),
    [entity, selected]
  )

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold">Fichas de Tendencia</h1>
        <p className="text-sm text-gray-500 mt-1">Margen ponderado por venta. Moneda: MXN.</p>
      </div>

      <div className="flex gap-2 flex-wrap">
        {ENTITIES.map(e => (
          <button
            key={e.value}
            onClick={() => { setEntity(e.value); setSelected(null) }}
            className={entity === e.value ? 'btn-primary' : 'btn-secondary'}
          >
            {e.label}
          </button>
        ))}
      </div>

      {summary.loading && <div className="text-sm text-gray-400">Cargando…</div>}
      {summary.error && <SinDato message={summary.error} />}
      {summary.data?.error && <SinDato message={summary.data.message ?? summary.data.error} />}

      {summary.data?.data && (
        <>
          <div className="card">
            <div className="flex items-center justify-between mb-1">
              <h3 className="font-medium text-sm">Margen por {ENTITIES.find(e => e.value === entity)?.label}</h3>
              {summary.data.date_from && (
                <span className="text-xs text-gray-400">Período: {fmtDate(summary.data.date_from)} — {fmtDate(summary.data.date_to)}</span>
              )}
            </div>
            <DataLineage
              table={summary.data.table}
              formula={summary.data.margin_formula}
              currency={summary.data.currency}
            />
            <ResponsiveContainer width="100%" height={220} className="mt-3">
              <BarChart data={summary.data.data.slice(0, 20)} onClick={(e: any) => e?.activeLabel && setSelected(e.activeLabel)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="entidad" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} unit="%" domain={[0, 'auto']} />
                <Tooltip formatter={(v: any) => [`${v}%`, 'Margen']} />
                <Bar dataKey="margen_pct" radius={[4,4,0,0]} cursor="pointer">
                  {summary.data.data.slice(0, 20).map((entry: any, i: number) => (
                    <Cell
                      key={i}
                      fill={entry.margen_pct < MARGIN_FLOOR ? '#ef4444' : '#3b82f6'}
                      opacity={selected === entry.entidad ? 1 : 0.8}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <p className="text-xs text-gray-400 mt-1">Rojo = por debajo del piso de margen {MARGIN_FLOOR}% <span className="policy-cite">§2.1</span>. Clic en una barra para ver tendencia.</p>
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-gray-500">
                  <th className="pb-2 pr-4">{ENTITIES.find(e => e.value === entity)?.label}</th>
                  <th className="pb-2 pr-4">Margen %</th>
                  <th className="pb-2 pr-4">Venta total</th>
                  <th className="pb-2 pr-4">Líneas</th>
                  <th className="pb-2">Último dato</th>
                </tr>
              </thead>
              <tbody>
                {summary.data.data.map((row: any, i: number) => (
                  <tr
                    key={i}
                    className={`border-b last:border-0 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800/50 ${selected === row.entidad ? 'bg-blue-50 dark:bg-blue-900/20' : ''}`}
                    onClick={() => setSelected(row.entidad)}
                  >
                    <td className="py-2 pr-4 font-medium">{row.entidad}</td>
                    <td className={`py-2 pr-4 font-semibold tabular-nums ${row.margen_pct < MARGIN_FLOOR ? 'text-red-600' : 'text-green-600'}`}>
                      {fmtPct(row.margen_pct)}
                    </td>
                    <td className="py-2 pr-4 font-mono text-xs">{fmtMXN(row.venta_total_mxn)} MXN</td>
                    <td className="py-2 pr-4 text-gray-500">{row.num_lineas}</td>
                    <td className="py-2 text-gray-500">{fmtDate(row.ultimo_dato)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {selected && trend.data?.data && (
        <div className="card">
          <h3 className="font-medium mb-1">Tendencia — {selected}</h3>
          <DataLineage formula={trend.data.margin_formula} currency={trend.data.currency} />
          <ResponsiveContainer width="100%" height={200} className="mt-3">
            <LineChart data={trend.data.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="mes" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} unit="%" />
              <Tooltip formatter={(v: any) => [`${v}%`, 'Margen']} />
              <Line type="monotone" dataKey="margen_pct" stroke="#3b82f6" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
