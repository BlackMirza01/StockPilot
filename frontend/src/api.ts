const TOKEN_KEY = 'stockpilot_token'

export type Role = 'admin' | 'buyer' | 'operator' | 'viewer'

export type Session = {
  access_token: string
  role: Role
  email: string
  full_name: string
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setSession(session: Session | null) {
  if (!session) {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem('stockpilot_session')
    return
  }
  localStorage.setItem(TOKEN_KEY, session.access_token)
  localStorage.setItem('stockpilot_session', JSON.stringify(session))
}

export function getSession(): Session | null {
  const raw = localStorage.getItem('stockpilot_session')
  if (!raw) return null
  try {
    return JSON.parse(raw) as Session
  } catch {
    return null
  }
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(
  path: string,
  options: RequestInit & { idempotencyKey?: string } = {},
): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.idempotencyKey) headers.set('Idempotency-Key', options.idempotencyKey)

  const res = await fetch(path, { ...options, headers })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') || ''
  if (ct.includes('application/json')) return res.json()
  return (await res.text()) as T
}
