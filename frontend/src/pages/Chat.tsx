import { useState, useRef, useEffect } from 'react'
import { api } from '../lib/api'
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'

interface Message { role: 'user' | 'assistant'; content: string; sql?: string; data?: any[]; chart_type?: string; chart_title?: string }

const SUGGESTIONS = [
  'Vendedores con menor margen',
  'Top 10 productos por venta',
  'Tendencia de margen mensual',
  'Clientes con mayor venta',
  'Margen por categoría',
  'Sucursal con mejor margen',
]

export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([
    { role: 'assistant', content: 'Hola. Pregúntame sobre los datos de Torvalia. Puedo mostrarte la consulta SQL usada y una gráfica con la respuesta.' }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [saveStatus, setSaveStatus] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async (q?: string) => {
    const question = q ?? input
    if (!question.trim() || loading) return
    setInput('')
    setMessages(m => [...m, { role: 'user', content: question }])
    setLoading(true)
    try {
      const r = await api.chat.ask({ question, save_as_report: false })
      setMessages(m => [...m, {
        role: 'assistant',
        content: r.error ? `Error: ${r.answer}` : r.answer,
        sql: r.sql,
        data: r.data,
        chart_type: r.chart_type,
        chart_title: r.chart_title,
      }])
    } catch (e: any) {
      setMessages(m => [...m, { role: 'assistant', content: `Error: ${e.message}` }])
    } finally {
      setLoading(false)
    }
  }

  const saveReport = async (msg: Message) => {
    const name = prompt('Nombre del reporte:')
    if (!name) return
    await api.chat.ask({ question: msg.content, save_as_report: true, report_name: name })
    setSaveStatus('✓ Reporte guardado')
    setTimeout(() => setSaveStatus(''), 3000)
  }

  const renderChart = (msg: Message) => {
    if (!msg.data || msg.data.length === 0) return null
    const keys = Object.keys(msg.data[0])
    const numKey = keys.find(k => typeof msg.data![0][k] === 'number' || !isNaN(Number(msg.data![0][k])))
    const labelKey = keys.find(k => k !== numKey)
    if (!numKey || !labelKey) return null

    const chartData = msg.data.slice(0, 20).map(r => ({ ...r, [labelKey]: String(r[labelKey]).slice(0, 20) }))

    if (msg.chart_type === 'line') {
      return (
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey={labelKey} tick={{ fontSize: 10 }} />
            <YAxis tick={{ fontSize: 10 }} />
            <Tooltip />
            <Line type="monotone" dataKey={numKey} stroke="#3b82f6" dot={false} strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      )
    }
    return (
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
          <XAxis dataKey={labelKey} tick={{ fontSize: 9 }} />
          <YAxis tick={{ fontSize: 10 }} />
          <Tooltip />
          <Bar dataKey={numKey} fill="#3b82f6" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    )
  }

  return (
    <div className="flex flex-col h-full max-w-3xl space-y-0" style={{ height: 'calc(100vh - 120px)' }}>
      <h1 className="text-2xl font-bold mb-4">Pregúntale a los Datos</h1>

      <div className="flex gap-2 flex-wrap mb-3">
        {SUGGESTIONS.map(s => (
          <button key={s} className="btn-secondary text-xs" onClick={() => send(s)}>{s}</button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto space-y-4 card">
        {messages.map((msg, i) => (
          <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
            <div className={`w-7 h-7 rounded-full flex-shrink-0 flex items-center justify-center text-xs font-bold ${msg.role === 'user' ? 'bg-brand-600 text-white' : 'bg-gray-200 dark:bg-gray-700'}`}>
              {msg.role === 'user' ? 'U' : 'M'}
            </div>
            <div className={`flex-1 space-y-2 ${msg.role === 'user' ? 'items-end flex flex-col' : ''}`}>
              <div className={`text-sm px-3 py-2 rounded-xl max-w-xl ${msg.role === 'user' ? 'bg-brand-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}>
                {msg.content}
              </div>
              {msg.sql && (
                <details className="text-xs">
                  <summary className="cursor-pointer text-gray-400 hover:text-gray-600">Ver consulta SQL</summary>
                  <pre className="mt-1 p-2 bg-gray-100 dark:bg-gray-800 rounded text-xs overflow-x-auto">{msg.sql}</pre>
                </details>
              )}
              {msg.data && msg.data.length > 0 && (
                <div className="w-full">
                  {renderChart(msg)}
                  <div className="overflow-x-auto mt-2">
                    <table className="text-xs w-full">
                      <thead><tr className="border-b text-gray-500">{Object.keys(msg.data[0]).map(k => <th key={k} className="pb-1 pr-3 text-left">{k}</th>)}</tr></thead>
                      <tbody>
                        {msg.data.slice(0, 10).map((row, ri) => (
                          <tr key={ri} className="border-b last:border-0">
                            {Object.values(row).map((v: any, vi) => <td key={vi} className="py-1 pr-3">{String(v ?? 'Sin dato')}</td>)}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <button className="btn-secondary text-xs mt-2" onClick={() => saveReport(msg)}>Guardar como reporte</button>
                  {saveStatus && <span className="text-xs text-green-600 ml-2">{saveStatus}</span>}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && <div className="text-sm text-gray-400 animate-pulse">Consultando…</div>}
        <div ref={bottomRef} />
      </div>

      <div className="flex gap-2 mt-3">
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && send()}
          placeholder="Escribe tu pregunta…"
          className="flex-1 border rounded-lg px-4 py-2 text-sm bg-white dark:bg-gray-800"
        />
        <button className="btn-primary" onClick={() => send()} disabled={loading || !input.trim()}>
          Enviar
        </button>
      </div>
    </div>
  )
}
