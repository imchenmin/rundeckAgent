/**
 * API service layer – communicates with the FastAPI backend.
 */

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

/** Execution records */
export const executions = {
  list: (params = {}) => {
    const qs = new URLSearchParams()
    if (params.project) qs.set('project', params.project)
    if (params.status) qs.set('status', params.status)
    if (params.days) qs.set('days', params.days)
    if (params.limit) qs.set('limit', params.limit)
    if (params.offset) qs.set('offset', params.offset)
    return request(`/api/executions/?${qs}`)
  },
  get: (id) => request(`/api/executions/${id}`),
  getLog: (id) => request(`/api/executions/${id}/log`),
  stats: () => request('/api/executions/stats'),
  listProjects: () => request('/api/executions/projects/list'),
}

/** Fingerprints */
export const fingerprints = {
  list: (jobId) => {
    const qs = jobId ? `?job_id=${jobId}` : ''
    return request(`/api/settings/fingerprints${qs}`)
  },
  create: (data) =>
    request('/api/settings/fingerprints', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  delete: (id) =>
    request(`/api/settings/fingerprints/${id}`, { method: 'DELETE' }),
}

/** Settings / Connection */
export const settings = {
  testConnection: () => request('/api/settings/test-connection'),
}

/** WebSocket connection */
export function connectWebSocket(onMessage) {
  const wsBase = API_BASE.replace(/^http/, 'ws')
  const ws = new WebSocket(`${wsBase}/ws`)

  ws.onopen = () => console.log('[WS] Connected')
  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      onMessage(data)
    } catch (e) {
      console.warn('[WS] Parse error:', e)
    }
  }
  ws.onclose = () => {
    console.log('[WS] Disconnected, reconnecting in 3s...')
    setTimeout(() => connectWebSocket(onMessage), 3000)
  }
  ws.onerror = (err) => console.error('[WS] Error:', err)

  // Heartbeat
  const interval = setInterval(() => {
    if (ws.readyState === WebSocket.OPEN) {
      ws.send('ping')
    }
  }, 30000)

  return () => {
    clearInterval(interval)
    ws.close()
  }
}
