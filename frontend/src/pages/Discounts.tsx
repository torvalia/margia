import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtMXN, fmtDate } from '../lib/format'
import SinDato from '../components/SinDato'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'

export default function Discounts() {
  const [excludeCancelled, setExcludeCancelled] = useState(false)
  const { data, loading, error } = useFetch(() => api.discounts.get(excludeCancelled), [excludeCancelled])
  const [draftMsg, setDraftMsg] = useState('')

  const prepareDraft = async (item: any, type: 'solicitud_descuento' | 'revision') => {
    const body = type === 'solicitud_descuento'
      ? `Solicitud de aprobación de descuento\n\nVendedor: ${item.vendedor}\nDescuento aplicado: ${item.descuento_pct}%\nNivel requerido: ${item.nivel_requerido} (${item.nivel_ref})\nExceso sobre tope: ${item.exceso_sobre_tope_pct}%\nImporte: ${fmtMXN(item.importe_mxn)} MXN\nFecha: ${item.fecha ?? 'Sin dato'}\n\nBorrador generado por Margia. Revísalo antes de usarlo; la app no lo envía.`
      : `Marcar para revisión\n\nVendedor: ${item.vendedor}\nDescuento: ${item.descuento_pct}%\nMotivo: descuento sin registro de aprobación (${item.nivel_ref})\n\nNota: sin registro de aprobación en los datos consultados no significa que haya una falta; requiere revisión de Finanzas y de la Dirección Comercial.`

    await api.drafts.create({
      type,
      title: `${type === 'solicitud_descuento' ? 'Solicitud desc.' : 'Revisión'} — ${item.vendedor}`,
      body,
      created_by: 'Analista',
      role: 'Analista',
    })
    setDraftMsg(`✓ Borrador guardado para ${item.vendedor}`)
    setTimeout(() => setDraftMsg(''), 3000)
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold">Descuentos Sin Aprobación</h1>
        {data && (
          <p className="text-sm text-gray-500 mt-1">
            Política: {data.policy_version} · <span className="policy-cite">{data.policy_ref}</span>
            {data.date_from && ` · Período: ${fmtDate(data.date_from)} — ${fmtDate(data.date_to)}`}
          </p>
        )}
      </div>

      <div className="flex items-center gap-3">
        <label className="flex items-center gap-2 text-sm cursor-pointer">
          <input type="checkbox" checked={excludeCancelled} onChange={e => setExcludeCancelled(e.target.checked)} className="rounded" />
          Excluir pedidos cancelados
        </label>
        {draftMsg && <span className="text-sm text-green-600">{draftMsg}</span>}
      </div>

      {loading && <div className="text-sm text-gray-400">Consultando base de datos…</div>}
      {error && <SinDato message={error} />}
      {data?.error && <SinDato message={data.message ?? data.error} />}

      {/* Policy levels reference */}
      {data?.discount_levels && (
        <div className="card">
          <h3 className="font-medium mb-3 text-sm">Niveles de aprobación vigentes</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            {data.discount_levels.slice(0, -1).map((lvl: any) => (
              <div key={lvl.role} className="text-center p-2 rounded-lg bg-gray-50 dark:bg-gray-800">
                <div className="text-xs text-gray-500">{lvl.role}</div>
                <div className="font-semibold">hasta {lvl.max_pct}%</div>
                <div className="policy-cite mt-1">{lvl.ref}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Monthly timeline */}
      {data?.monthly_timeline?.length > 0 && (
        <div className="card">
          <h3 className="font-medium mb-3 text-sm">Línea de tiempo mensual</h3>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={data.monthly_timeline}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="mes" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: any) => [v, 'Pedidos']} />
              <Line type="monotone" dataKey="count" stroke="#3b82f6" dot={false} strokeWidth={2} name="Pedidos" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      {data?.data && (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="pb-2 pr-4">Vendedor</th>
                <th className="pb-2 pr-4">Descuento</th>
                <th className="pb-2 pr-4">Exceso</th>
                <th className="pb-2 pr-4">Nivel requerido</th>
                <th className="pb-2 pr-4">Importe</th>
                <th className="pb-2 pr-4">Fecha</th>
                <th className="pb-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {data.data.slice(0, 50).map((item: any, i: number) => (
                <tr key={i} className="border-b last:border-0 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="py-2 pr-4 font-medium">{item.vendedor}</td>
                  <td className="py-2 pr-4 font-semibold text-orange-600">{item.descuento_pct}%</td>
                  <td className="py-2 pr-4">
                    {item.exceso_sobre_tope_pct > 0 ? (
                      <span className="text-red-600 font-medium">+{item.exceso_sobre_tope_pct}%</span>
                    ) : <span className="text-green-600">—</span>}
                  </td>
                  <td className="py-2 pr-4">
                    <span className="text-sm">{item.nivel_requerido}</span>
                    <span className="ml-1 policy-cite">{item.nivel_ref}</span>
                  </td>
                  <td className="py-2 pr-4 font-mono text-xs">{fmtMXN(item.importe_mxn)}</td>
                  <td className="py-2 pr-4 text-gray-500">{fmtDate(item.fecha)}</td>
                  <td className="py-2 flex gap-1">
                    <button className="btn-secondary text-xs" onClick={() => prepareDraft(item, 'solicitud_descuento')}>Solicitar aprobación</button>
                    <button className="btn-secondary text-xs" onClick={() => prepareDraft(item, 'revision')}>Marcar revisión</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.data.length === 0 && <div className="text-sm text-gray-400 py-4 text-center">No se encontraron descuentos sin aprobación.</div>}
        </div>
      )}

      <p className="text-xs text-gray-400 italic">
        Sin registro de aprobación en los datos consultados no significa que haya una falta; requiere revisión de Finanzas y de la Dirección Comercial.
      </p>
    </div>
  )
}
