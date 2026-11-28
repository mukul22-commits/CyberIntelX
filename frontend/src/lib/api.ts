const TOKEN_KEY = 'cix_access_token'
const REFRESH_KEY = 'cix_refresh_token'

/**
 * Base URL for the API.
 *
 * Dev: Vite proxies `/api` to http://localhost:8000.
 * Production: set `VITE_API_BASE_URL` (e.g. https://cix-api.onrender.com/api/v1)
 * or serve the SPA behind a reverse proxy that forwards `/api` to FastAPI.
 */
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export function saveTokens(tokens: TokenPair): void {
  localStorage.setItem(TOKEN_KEY, tokens.access_token)
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token)
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(REFRESH_KEY)
}

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const isFormData = options.body instanceof FormData
  if (!isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getAccessToken()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })

  if (response.status === 401) {
    const refreshed = await tryRefresh()
    if (refreshed) {
      return request<T>(path, options)
    }
    clearTokens()
    window.location.href = '/login'
    throw new ApiError(401, 'Session expired')
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`
    try {
      const body = await response.json()
      const detail = body.detail
      message = typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : body.error || message
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(response.status, message)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

let refreshInFlight: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  // Collapse concurrent 401s into a single refresh call: the backend rotates
  // (and revokes) refresh tokens, so parallel refreshes would invalidate each other.
  if (refreshInFlight) {
    return refreshInFlight
  }
  refreshInFlight = (async () => {
    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      return false
    }
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
      if (!response.ok) {
        return false
      }
      const tokens = (await response.json()) as TokenPair
      saveTokens(tokens)
      return true
    } catch {
      return false
    }
  })()
  try {
    return await refreshInFlight
  } finally {
    refreshInFlight = null
  }
}

export async function download(path: string, filename: string): Promise<void> {
  const token = getAccessToken()
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!response.ok) {
    throw new ApiError(response.status, `Download failed (${response.status})`)
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body === undefined ? undefined : JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, form: FormData) =>
    request<T>(path, { method: 'POST', body: form, headers: {} }),
}

export interface UserInfo {
  id: string
  email: string
  full_name: string
  role: string
  is_active: boolean
}

export interface ComplaintsKpis {
  total: number
  window_days: number
  status_funnel: Record<string, number>
  by_category: Record<string, number>
  daily_trend: Record<string, number>
}

export interface CasesKpis {
  total: number
  open: number
  closed: number
  mttr_days: number | null
  sla_target_days: number
  by_category: Record<string, number>
  by_priority: Record<string, number>
}

export interface IocKpis {
  total: number
  new_in_window: number
  by_type: Record<string, number>
  by_severity: Record<string, number>
}

export interface OfficerKpi {
  officer_id: string
  full_name: string
  email: string
  total_assigned: number
  open: number
  resolved: number
  sla_hit_rate: number | null
}

export interface CaseSummary {
  id: string
  case_number: string
  title: string
  category: string
  priority: string
  status: string
  assigned_officer_id: string | null
  created_at: string
}