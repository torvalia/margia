const BASE = '/api'

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`)
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json()
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json()
}

export const api = {
  health: () => get<{ status: string; today: string; version: string }>('/health'),
  meta: {
    tables: () => get<any>('/meta/tables'),
    freshness: () => get<any>('/meta/freshness'),
  },
  policy: {
    get: () => get<any>('/policy'),
    simulate: (overrides: any) => post<any>('/policy/simulate', overrides),
  },
  alerts: {
    get: () => get<any>('/alerts'),
  },
  margins: {
    summary: (entity: string) => get<any>(`/margins/summary?entity=${entity}`),
    trend: (entity: string, value: string) => get<any>(`/margins/trend?entity=${entity}&value=${encodeURIComponent(value)}`),
  },
  discounts: {
    get: (excludeCancelled?: boolean) => get<any>(`/discounts${excludeCancelled ? '?exclude_cancelled=true' : ''}`),
  },
  costs: {
    get: () => get<any>('/costs'),
  },
  simulator: {
    run: (body: any) => post<any>('/simulator/run', body),
    scenarios: () => get<any>('/simulator/scenarios'),
    save: (body: any) => post<any>('/simulator/scenarios', body),
  },
  chat: {
    ask: (body: any) => post<any>('/chat', body),
    reports: () => get<any>('/chat/reports'),
  },
  drafts: {
    list: (status?: string) => get<any>(`/drafts${status ? `?status=${status}` : ''}`),
    create: (body: any) => post<any>('/drafts', body),
    action: (id: string, body: any) => post<any>(`/drafts/${id}/action`, body),
    audit: () => get<any>('/drafts/audit/log'),
  },
}
