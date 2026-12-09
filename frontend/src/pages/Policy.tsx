import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import SinDato from '../components/SinDato'

export default function Policy() {
  const { data, loading } = useFetch(() => api.policy.get())
  const [override, setOverride] = useState<any>({})
  const [simResult, setSimResult] = useState<any>(null)

  const simulate = async () => {
    const r = await api.policy.simulate(override)
    setSimResult(r)
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold">Política Vigente</h1>
        {data && <p className="text-sm text-gray-500 mt-1">{data.version}</p>}
      </div>

      {loading && <div className="text-sm text-gray-400">Cargando…</div>}

      {data?.rules && (
        <div className="card space-y-3">
          {data.rules.map((rule: any) => (
            <div key={rule.ref} className="flex items-start gap-4 p-3 rounded-lg bg-gray-50 dark:bg-gray-800">
              <span className="policy-cite flex-shrink-0 mt-0.5">{rule.ref}</span>
              <div className="flex-1">
                <div className="font-medium text-sm">{rule.name}</div>
                <div className="text-sm text-gray-600 dark:text-gray-400">{rule.description}</div>
              </div>
              <div className="text-lg font-bold flex-shrink-0">{rule.value} {rule.unit}</div>
            </div>
          ))}
        </div>
      )}

      <div className="card space-y-4">
        <h3 className="font-semibold text-sm">Simular cambio de umbral</h3>
        <p className="text-xs text-gray-400 italic">Solo para simulación — no modifica la política oficial.</p>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="data-label block mb-1">Piso de margen (%)</label>
            <input type="number" step="0.5" className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800" placeholder="Ej: 20"
              onChange={e => setOverride((o: any) => ({ ...o, margin_floor_pct: e.target.value ? Number(e.target.value) : undefined }))} />
          </div>
          <div>
            <label className="data-label block mb-1">Umbral alza de costo (%)</label>
            <input type="number" step="0.5" className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800" placeholder="Ej: 7"
              onChange={e => setOverride((o: any) => ({ ...o, cost_increase_threshold_pct: e.target.value ? Number(e.target.value) : undefined }))} />
          </div>
        </div>
        <button className="btn-secondary" onClick={simulate}>Ver simulación</button>
        {simResult && (
          <div className="text-sm text-orange-600 font-medium p-3 bg-orange-50 dark:bg-orange-900/20 rounded-lg">
            Simulación activa: {JSON.stringify(simResult.overrides)}. Esta simulación no modifica las reglas reales.
          </div>
        )}
      </div>
    </div>
  )
}
