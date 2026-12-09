import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { fmtDate } from '../lib/format'
import StatusBadge from '../components/StatusBadge'

const ROLES = ['Analista', 'Gerente Comercial', 'Director Comercial', 'Finanzas']

export default function Drafts() {
  const [role, setRole] = useState('Analista')
  const [actor, setActor] = useState('')
  const [comment, setComment] = useState('')
  const [actionMsg, setActionMsg] = useState('')
  const { data, refetch } = useFetch(() => api.drafts.list())
  const { data: audit } = useFetch(() => api.drafts.audit())

  const act = async (did: string, action: string) => {
    if (!actor.trim()) { setActionMsg('Escribe tu nombre antes de actuar'); return }
    await api.drafts.action(did, { action, actor, role, comment })
    setActionMsg(`✓ Acción "${action}" aplicada`)
    setTimeout(() => setActionMsg(''), 3000)
    refetch()
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <h1 className="text-2xl font-bold">Borradores y Aprobaciones</h1>

      <div className="card flex gap-4 items-end flex-wrap">
        <div>
          <label className="data-label block mb-1">Tu nombre</label>
          <input value={actor} onChange={e => setActor(e.target.value)} placeholder="Nombre del revisor" className="border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800" />
        </div>
        <div>
          <label className="data-label block mb-1">Rol</label>
          <select value={role} onChange={e => setRole(e.target.value)} className="border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800">
            {ROLES.map(r => <option key={r}>{r}</option>)}
          </select>
        </div>
        <div className="flex-1">
          <label className="data-label block mb-1">Comentario (opcional)</label>
          <input value={comment} onChange={e => setComment(e.target.value)} placeholder="Comentario sobre la decisión" className="w-full border rounded-lg px-3 py-2 text-sm bg-white dark:bg-gray-800" />
        </div>
        {actionMsg && <span className="text-sm text-green-600">{actionMsg}</span>}
      </div>

      <div className="space-y-3">
        {data?.drafts?.length === 0 && <p className="text-sm text-gray-400">No hay borradores. Los borradores se crean en Alzas de Costo, Descuentos y el Chat.</p>}
        {data?.drafts?.map((d: any) => (
          <div key={d.id} className="card space-y-3">
            <div className="flex items-start gap-3 flex-wrap">
              <div className="flex-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-medium">{d.title}</span>
                  <StatusBadge status={d.status} />
                  <span className="text-xs text-gray-400">{d.type}</span>
                </div>
                <div className="text-xs text-gray-400 mt-0.5">Creado por {d.created_by} · {fmtDate(d.created_at)}</div>
              </div>
              {d.status === 'borrador' && (
                <div className="flex gap-2">
                  {['Gerente Comercial', 'Director Comercial', 'Finanzas'].includes(role) && (
                    <>
                      <button className="btn-primary text-xs" onClick={() => act(d.id, 'approve')}>Aprobar</button>
                      <button className="bg-red-100 hover:bg-red-200 text-red-700 px-3 py-1.5 rounded-lg text-xs font-medium" onClick={() => act(d.id, 'reject')}>Rechazar</button>
                    </>
                  )}
                  <button className="btn-secondary text-xs" onClick={() => act(d.id, 'mark_review')}>Marcar para revisión</button>
                </div>
              )}
            </div>
            <pre className="text-xs bg-gray-50 dark:bg-gray-800 rounded-lg p-3 whitespace-pre-wrap font-mono">{d.body}</pre>
            <p className="text-xs text-gray-400 italic">{d.note}</p>
            {d.history?.length > 0 && (
              <details className="text-xs">
                <summary className="cursor-pointer text-gray-400">Historial ({d.history.length})</summary>
                <div className="mt-1 space-y-1">
                  {d.history.map((h: any, i: number) => (
                    <div key={i} className="ml-3 text-gray-500">{fmtDate(h.at)} — {h.action} por {h.actor} ({h.role}){h.comment ? `: ${h.comment}` : ''}</div>
                  ))}
                </div>
              </details>
            )}
          </div>
        ))}
      </div>

      {audit?.log?.length > 0 && (
        <div className="card">
          <h3 className="font-medium mb-3 text-sm">Bitácora de acciones</h3>
          <table className="w-full text-xs">
            <thead><tr className="border-b text-gray-500 text-left"><th className="pb-1 pr-3">Fecha</th><th className="pb-1 pr-3">Borrador</th><th className="pb-1 pr-3">Acción</th><th className="pb-1 pr-3">Actor</th><th className="pb-1">Rol</th></tr></thead>
            <tbody>
              {audit.log.map((e: any, i: number) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-1 pr-3">{fmtDate(e.at)}</td>
                  <td className="py-1 pr-3">{e.draft_title}</td>
                  <td className="py-1 pr-3 font-medium">{e.action}</td>
                  <td className="py-1 pr-3">{e.actor}</td>
                  <td className="py-1">{e.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
