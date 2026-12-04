import type { LeadDetail, LeadRow, LogsResponse } from '../types/api'

const getToken = (): string | null => localStorage.getItem('dashboard_token')

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers as Record<string, string> | undefined),
    },
  })

  if (res.status === 401) {
    localStorage.removeItem('dashboard_token')
    window.location.reload()
    // unreachable, but satisfies TypeScript
    throw new Error('Unauthorized')
  }

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text()}`)
  }

  return res.json() as Promise<T>
}

export const api = {
  getLeads: (): Promise<LeadRow[]> => apiFetch('/api/leads'),

  getLead: (email: string): Promise<LeadDetail> =>
    apiFetch(`/api/leads/${encodeURIComponent(email)}`),

  updateState: (email: string, state: string): Promise<LeadRow> =>
    apiFetch(`/api/leads/${encodeURIComponent(email)}/state`, {
      method: 'PATCH',
      body: JSON.stringify({ state }),
    }),

  getLogs: (): Promise<LogsResponse> => apiFetch('/api/logs'),

  getLeadLogs: (email: string): Promise<LogsResponse> =>
    apiFetch(`/api/leads/${encodeURIComponent(email)}/logs`),
}

/** Build the SSE URL for /api/logs/stream, embedding the token as a query param
 * (EventSource doesn't support custom headers). */
export function sseLogsUrl(): string {
  const token = getToken()
  const params = token ? `?token=${encodeURIComponent(token)}` : ''
  return `/api/logs/stream${params}`
}
