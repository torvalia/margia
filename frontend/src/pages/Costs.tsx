import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtMXN, fmtDate } from '../lib/format'
import SinDato from '../components/SinDato'

function DraftModal({ item, onClose }: { item: any; onClose: () => void }) {
  const [saved, setSaved] = useState(false)
  const body = `Aviso de alza de costo\n\nProducto: ${item.producto}\nProveedor: ${item.proveedor}\nIncremento: ${item.incremento_pct}%\nFecha de alza: ${item.fecha_alza ?? 'Sin dato'}\nCosto anterior: ${fmtMXN(item.costo_anterior_mxn)}\nCosto nuevo: ${fmtMXN(item.costo_nuevo_mxn)}\nPrecio de lista propuesto: ${fmtMXN(item.precio_lista_propuesto_mxn)}\nSeveridad: ${item.severidad}\n\nFórmula: ${item.formula_precio_propuesto}\n\nBorrador generado por Margia. Revísalo antes de usarlo; la app no lo envía.`

  const save = async () => {
    await api.drafts.create({
      type: 'aviso_alza_costo',
      title: `Aviso alza — ${item.producto}`,
      body,
      related_entity: item.producto,
      created_by: 'Analista',
      role: 'Analista',
    })
    setSaved(true)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-gray-900 rounded-xl border shadow-xl p-6 max-w-lg w-full mx-4">
        <h3 className="font-semibold mb-3">Borrador — Aviso de Alza</h3>
        <textarea className="w-full h-48 text-sm border rounded-lg p-3 bg-gray-50 dark:bg-gray-800 font-mono" readOnly value={body} />
        <p className="text-xs text-gray-400 mt-2 italic">Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.</p>
        <div className="flex gap-2 mt-4">
          {saved ? (
            <span className="text-sm text-green-600">✓ Guardado en Borradores</span>
          ) : (
            <button className="btn-primary" onClick={save}>Guardar en Borradores</button>
          )}
          <button className="btn-secondary" onClick={onClose}>Cerrar</button>
        </div>
      </div>
    </div>
  )
}

export default function Costs() {
  const { data, loading, error } = useFetch(() => api.costs.get())
  const [draft, setDraft] = useState<any>(null)

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold">Alzas de Costo</h1>
        {data && (
          <p className="text-sm text-gray-500 mt-1">
            Umbral: {data.threshold_pct}% · Aviso: {data.notice_business_days} días hábiles · Revisión lista: {data.list_review_days} días ·{' '}
            <span className="policy-cite">{data.policy_ref}</span>
          </p>
        )}
      </div>

      {loading && <div className="text-sm text-gray-400">Consultando base de datos…</div>}
      {error && <SinDato message={error} />}
      {data?.error && <SinDato message={data.message ?? data.error} />}

      {data?.data && (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="pb-2 pr-4">Producto</th>
                <th className="pb-2 pr-4">Proveedor</th>
                <th className="pb-2 pr-4">Alza</th>
                <th className="pb-2 pr-4">Severidad</th>
                <th className="pb-2 pr-4">Fecha</th>
                <th className="pb-2 pr-4">Días hábiles</th>
                <th className="pb-2 pr-4">Precio propuesto</th>
                <th className="pb-2">Acción</th>
              </tr>
            </thead>
            <tbody>
              {data.data.map((item: any, i: number) => (
                <tr key={i} className="border-b last:border-0 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="py-2 pr-4 font-medium">{item.producto}</td>
                  <td className="py-2 pr-4 text-gray-600 dark:text-gray-400">{item.proveedor}</td>
                  <td className="py-2 pr-4 font-semibold text-orange-600">{item.incremento_pct}%</td>
                  <td className="py-2 pr-4">
                    <span className="px-2 py-0.5 rounded-full text-xs font-medium" style={{ backgroundColor: item.severidad_color + '20', color: item.severidad_color }}>
                      {item.severidad}
                    </span>
                    <span className="ml-1 policy-cite">{item.severidad_ref}</span>
                  </td>
                  <td className="py-2 pr-4 text-gray-500">{fmtDate(item.fecha_alza)}</td>
                  <td className="py-2 pr-4">
                    {item.dias_habiles_transcurridos != null ? (
                      <span className={item.aviso_vencido ? 'text-red-600 font-medium' : 'text-green-600'}>
                        {item.dias_habiles_transcurridos} / {item.plazo_aviso_dias_habiles}
                        {item.aviso_vencido && ' ⚠'}
                      </span>
                    ) : <span className="sin-dato">Sin dato</span>}
                  </td>
                  <td className="py-2 pr-4 font-mono">
                    {item.precio_lista_propuesto_mxn ? (
                      <span title={item.formula_precio_propuesto}>{fmtMXN(item.precio_lista_propuesto_mxn)} MXN</span>
                    ) : <span className="sin-dato">Sin dato</span>}
                  </td>
                  <td className="py-2">
                    <button className="btn-secondary text-xs" onClick={() => setDraft(item)}>
                      Preparar aviso
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.data.length === 0 && <div className="text-sm text-gray-400 py-4 text-center">No se encontraron alzas superiores al umbral.</div>}
        </div>
      )}

      {draft && <DraftModal item={draft} onClose={() => setDraft(null)} />}
    </div>
  )
}
