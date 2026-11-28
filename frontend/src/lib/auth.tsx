import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, clearTokens, saveTokens, type TokenPair, type UserInfo } from './api'

export interface LoginResult {
  user?: UserInfo
  mfa_required?: boolean
  mfa_token?: string
}

interface AuthContextValue {
  user: UserInfo | null
  loading: boolean
  login: (email: string, password: string) => Promise<LoginResult>
  completeMfa: (mfaToken: string, code: string) => Promise<UserInfo>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('cix_access_token')
    if (!token) {
      setLoading(false)
      return
    }
    api
      .get<UserInfo>('/auth/me')
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false))
  }, [])

  async function login(email: string, password: string): Promise<LoginResult> {
    const res = await api.post<TokenPair & { mfa_required?: boolean; mfa_token?: string; user?: UserInfo }>('/auth/login', { email, password })
    if (res.mfa_required && res.mfa_token) {
      return { mfa_required: true, mfa_token: res.mfa_token }
    }
    saveTokens(res)
    const me = res.user ?? await api.get<UserInfo>('/auth/me')
    setUser(me)
    return { user: me }
  }

  async function completeMfa(mfaToken: string, code: string): Promise<UserInfo> {
    const tokens = await api.post<TokenPair>('/auth/mfa/verify', { mfa_token: mfaToken, code })
    saveTokens(tokens)
    const me = await api.get<UserInfo>('/auth/me')
    setUser(me)
    return me
  }

  async function logout(): Promise<void> {
    try {
      await api.post('/auth/logout', { refresh_token: localStorage.getItem('cix_refresh_token') })
    } catch {
      /* ignore logout errors */
    }
    clearTokens()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, completeMfa, logout }}>{children}</AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return ctx
}
