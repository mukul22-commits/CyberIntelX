import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, clearTokens, saveTokens, type TokenPair, type UserInfo } from './api'

interface AuthContextValue {
  user: UserInfo | null
  loading: boolean
  login: (email: string, password: string) => Promise<UserInfo>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .get<UserInfo>('/auth/me')
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false))
  }, [])

  async function login(email: string, password: string): Promise<UserInfo> {
    const tokens = await api.post<TokenPair>('/auth/login', { email, password })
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
    <AuthContext.Provider value={{ user, loading, login, logout }}>{children}</AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return ctx
}