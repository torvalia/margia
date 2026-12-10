import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { fmtMXN, fmtPct } from '../lib/format'
import SinDato from '../components/SinDato'

const ENTITY_TYPES = [
  { value: 'product', label: 'Producto' },
  { value: 'supplier', label: 'Proveedor' },
  { value: 'category', label: 'Categoría' },
  { value: 'customer', label: 'Cliente' },
  { value: 'branch', label: 'Sucursal' },
]

export default function Simulator() {
  const [entityType, setEntityType] = useState('product')
  const [entityValue, setEntityValue] = useState('')
  const [options, setOptions] = useState<string[]>([])
  const [loadingOptions, setLoadingOptions] = useState(false)
  const [priceChg, setPriceChg] = useState(0)
  const [volChg, setVolChg] = useState(0)
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [scenarioName, setScenarioName] = useState('')
  const [scenarios, setScenarios] = useState<any[]>([])

  // Load dropdown options whenever entity type changes
  useEffect(() => {
    setEntityValue('')
    setOptions([])
    setLoadingOptions(true)
    fetch(`/api/simulator/options?entity_type=${entityType}`)
      .then(r => r.json())
      .then(d => setOptions(d.options ?? []))
      .catch(() => setOptions([]))
      .finally(() => setLoadingOptions(false))
  }, [entityType])

  const run = async () => {
    if (!entityValue.trim()) return
    setLoading(true); setError(''); setSaved(false)
    try {
      const r = await api.simulator.run({ entity_type: entityType, entity_value: entityValue, new_price_pct_change: priceChg, volume_change_pct: volChg })
      setResult(r)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const saveScenario = async () => {
    if (!result || !scenarioName) return
    await api.simulator.save({ name: scenarioName, request: { entity_type: entityType, entity_value: entityValue, new_price_pct_change: priceChg, volume_change_pct: volChg }, result })
    const sc = await api.simulator.scenarios()
    setScenarios(sc.scenarios)
    setSaved(true)
  }

  const SCENARIO_COLORS: Record<string, string> = { Prudente: 'bg-blue-50 dark:bg-blue-900/20 border-blue-200', Esperado: 'bg-purple-50 dark:bg-purple-900/20 border-purple-200', Exigente: 'bg-orange-50 dark:bg-orange-900/20 border-orange-200' }

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold">Simulador ¿Qué pasa si…?</h1>
        <p className="text-sm text-gray-500 mt-1">Estimación — no es una garantía. Los supuestos de volumen son editables.</p>
      </div>

      <div className="card space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="data-label block mb-1">Tipo de entidad</label>
            <select value={entityType} onChange={e => setEntityType(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800">
              {ENTITY_TYPES.map(e => <option key={e.value} value={e.value}>{e.label}</option>)}
            </select>
          </div>
          <div>
            <label className="data-label block mb-1">
              {ENTITY_TYPES.find(e => e.value === entityType)?.label}
              {loadingOptions && <span className="ml-2 text-xs text-gray-400">Cargando…</span>}
            </label>
            {options.length > 0 ? (
              <select
                value={entityValue}
                onChange={e => setEntityValue(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800"
              >
                <option value="">— Selecciona —</option>
                {options.map(opt => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            ) : (
              <input
                value={entityValue}
                onChange={e => setEntityValue(e.target.value)}
                placeholder={loadingOptions ? 'Cargando opciones…' : `Nombre del ${ENTITY_TYPES.find(e => e.value === entityType)?.label.toLowerCase()}`}
                className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800"
                disabled={loadingOptions}
              />
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="data-label block mb-1">Cambio de precio: {priceChg > 0 ? '+' : ''}{priceChg}%</label>
            <input type="range" min={-30} max={50} step={0.5} value={priceChg} onChange={e => setPriceChg(Number(e.target.value))} className="w-full" />
          </div>
          <div>
            <label className="data-label block mb-1">Cambio de volumen: {volChg > 0 ? '+' : ''}{volChg}%</label>
            <input type="range" min={-50} max={50} step={1} value={volChg} onChange={e => setVolChg(Number(e.target.value))} className="w-full" />
          </div>
        </div>

        <button className="btn-primary" onClick={run} disabled={loading || !entityValue}>
          {loading ? 'Simulando…' : 'Simular'}
        </button>
      </div>

      {error && <SinDato message={error} />}

      {result?.error && <SinDato message={result.message ?? result.error} />}

      {result?.base && (
        <>
          <div className="card">
            <h3 className="font-medium mb-3">Base actual — {result.entity_value}</h3>
            <div className="grid grid-cols-3 gap-4 text-center">
              <div><div className="data-label">Venta total</div><div className="text-lg font-bold">{fmtMXN(result.base.venta_total_mxn)}</div></div>
              <div><div className="data-label">Costo total</div><div className="text-lg font-bold">{fmtMXN(result.base.costo_total_mxn)}</div></div>
              <div><div className="data-label">Margen actual</div><div className={`text-lg font-bold ${result.base.margen_pct < 18 ? 'text-red-600' : 'text-green-600'}`}>{fmtPct(result.base.margen_pct)}</div></div>
            </div>
            <div className="text-xs text-gray-400 mt-2 font-mono">{result.base.formula} · Moneda: {result.base.currency}</div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {result.scenarios.map((sc: any) => (
              <div key={sc.escenario} className={`card border ${SCENARIO_COLORS[sc.escenario] ?? ''}`}>
                <div className="font-semibold mb-2">{sc.escenario}</div>
                <div className="space-y-1 text-sm">
                  <div className="flex justify-between"><span className="text-gray-500">Precio Δ</span><span>{sc.precio_delta_pct > 0 ? '+' : ''}{sc.precio_delta_pct}%</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Volumen Δ</span><span>{sc.volumen_delta_pct > 0 ? '+' : ''}{sc.volumen_delta_pct}%</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Venta</span><span className="font-mono">{fmtMXN(sc.venta_total_mxn)} MXN</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Margen</span>
                    <span className={`font-bold ${sc.margen_pct < 18 ? 'text-red-600' : 'text-green-600'}`}>{fmtPct(sc.margen_pct)}</span>
                  </div>
                  {sc.bajo_piso_politica && (
                    <div className="text-xs text-red-600 font-medium mt-1">⚠ Por debajo del piso {sc.piso_politica_pct}% <span className="policy-cite">{sc.policy_ref}</span></div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="card flex gap-3 items-end">
            <div className="flex-1">
              <label className="data-label block mb-1">Nombre del escenario</label>
              <input value={scenarioName} onChange={e => setScenarioName(e.target.value)} placeholder="Ej: Alza proveedor ABC — Q3" className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800" />
            </div>
            <button className="btn-secondary" onClick={saveScenario} disabled={!scenarioName || saved}>
              {saved ? '✓ Guardado' : 'Guardar escenario'}
            </button>
          </div>

          <p className="text-xs text-gray-400 italic">Estimación — los supuestos de volumen son editables. No es una garantía.</p>
        </>
      )}

      {scenarios.length > 1 && (
        <div className="card overflow-x-auto">
          <h3 className="font-medium mb-3 text-sm">Comparación de escenarios guardados</h3>
          <table className="w-full text-sm">
            <thead><tr className="border-b text-gray-500 text-left"><th className="pb-2 pr-4">Nombre</th><th className="pb-2 pr-4">Margen base</th><th className="pb-2">Escenario esperado</th></tr></thead>
            <tbody>
              {scenarios.map((sc: any) => (
                <tr key={sc.id} className="border-b last:border-0">
                  <td className="py-2 pr-4 font-medium">{sc.name}</td>
                  <td className="py-2 pr-4">{fmtPct(sc.result?.base?.margen_pct)}</td>
                  <td className="py-2">{fmtPct(sc.result?.scenarios?.find((s: any) => s.escenario === 'Esperado')?.margen_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
