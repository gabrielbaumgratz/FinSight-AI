// Cliente HTTP: access token só em memória; refresh por cookie HttpOnly; tenant no cabeçalho.

export class ApiError extends Error {
  status: number
  detail: string
  body: Record<string, unknown>
  constructor(status: number, body: Record<string, unknown>) {
    super(String(body.detail ?? body.title ?? `HTTP ${status}`))
    this.status = status
    this.detail = String(body.detail ?? body.title ?? '')
    this.body = body
  }
}

const BASE = '/api/v1'
let accessToken: string | null = null
let organizationId: string | null = null
let refreshing: Promise<boolean> | null = null
let onSessionLost: (() => void) | null = null

export const session = {
  setToken(token: string | null) {
    accessToken = token
  },
  hasToken: () => accessToken !== null,
  setOrganization(id: string | null) {
    organizationId = id
  },
  get organizationId() {
    return organizationId
  },
  onLost(cb: () => void) {
    onSessionLost = cb
  },
}

export async function refreshAccess(): Promise<boolean> {
  if (!refreshing) {
    refreshing = fetch(`${BASE}/auth/refresh`, { method: 'POST', credentials: 'same-origin' })
      .then(async (r) => {
        if (!r.ok) return false
        accessToken = (await r.json()).access_token
        return true
      })
      .catch(() => false)
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing
}

function headers(extra?: HeadersInit, json = true): Headers {
  const h = new Headers(extra)
  if (json && !h.has('Content-Type')) h.set('Content-Type', 'application/json')
  if (accessToken) h.set('Authorization', `Bearer ${accessToken}`)
  if (organizationId) h.set('X-Organization-ID', organizationId)
  return h
}

export async function rawRequest(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const isForm = init.body instanceof FormData
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    credentials: 'same-origin',
    headers: headers(init.headers, !isForm),
  })
  if (res.status === 401 && retry && !path.startsWith('/auth/')) {
    if (await refreshAccess()) return rawRequest(path, init, false)
    onSessionLost?.()
  }
  return res
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await rawRequest(path, init)
  if (!res.ok) {
    let body: Record<string, unknown> = {}
    try {
      body = await res.json()
    } catch {
      body = { detail: res.statusText }
    }
    throw new ApiError(res.status, body)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) => request<T>(path, { method: 'PUT', body: JSON.stringify(body) }),
  patch: <T>(path: string, body: unknown) => request<T>(path, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: 'POST', body: form }),
}

/** Lê um arquivo protegido (PDF) com o token, devolvendo um Blob para o visualizador. */
export async function fetchBlob(path: string): Promise<Blob> {
  const res = await rawRequest(path)
  if (!res.ok) throw new ApiError(res.status, { detail: res.statusText })
  return res.blob()
}

export interface SSEEvent {
  event: string
  data: Record<string, unknown>
}

/** POST com resposta text/event-stream, lida incrementalmente. */
export async function* streamSSE(path: string, body: unknown, signal?: AbortSignal): AsyncGenerator<SSEEvent> {
  const res = await rawRequest(path, { method: 'POST', body: JSON.stringify(body), signal })
  if (!res.ok || !res.body) {
    let detail: Record<string, unknown> = {}
    try {
      detail = await res.json()
    } catch {
      detail = { detail: res.statusText }
    }
    throw new ApiError(res.status, detail)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx: number
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      let event = 'message'
      let data = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event: ')) event = line.slice(7)
        else if (line.startsWith('data: ')) data += line.slice(6)
      }
      if (data) yield { event, data: JSON.parse(data) }
    }
  }
}
