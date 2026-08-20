const TOKEN_KEY = 'cix_access_token'
const REFRESH_KEY = 'cix_refresh_token'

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
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }
  const token = getAccessToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`/api/v1${path}`, { ...options, headers })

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
      message = body.detail || body.error || message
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

async function tryRefresh(): Promise<boolean> {
  const refreshToken = getRefreshToken()
  if (!refreshToken) {
    return false
  }
  try {
    const response = await fetch('/api/v1/auth/refresh', {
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
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body === undefined ? undefined : JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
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