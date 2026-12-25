import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, clearTokens, setTokens } from './api'

export type Me = {
  id: number
  email: string
  first_name: string
  last_name: string
  name: string
  role: string
  department: number | null
  department_name?: string | null
  phone?: string
  job_title?: string
  mfa_enabled: boolean
  permissions: string[]
  team_ids: number[]
}

type LoginResult = { mfa_required?: boolean; detail?: string; user?: Me }

type AuthContextValue = {
  user: Me | null
  loading: boolean
  login: (email: string, password: string, otp?: string) => Promise<LoginResult>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
  hasPerm: (code: string) => boolean
  isAgent: boolean
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(() => {
    try {
      const raw = localStorage.getItem('user')
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(true)

  const refreshUser = useCallback(async () => {
    try {
      const me = await api<Me>('/auth/me/')
      setUser(me)
      localStorage.setItem('user', JSON.stringify(me))
    } catch {
      setUser(null)
    }
  }, [])

  useEffect(() => {
    const token = localStorage.getItem('access')
    if (!token) {
      setLoading(false)
      return
    }
    refreshUser().finally(() => setLoading(false))
    const onLogout = () => {
      setUser(null)
    }
    window.addEventListener('auth:logout', onLogout)
    return () => window.removeEventListener('auth:logout', onLogout)
  }, [refreshUser])

  const login = useCallback(async (email: string, password: string, otp?: string): Promise<LoginResult> => {
    try {
      const data = await api<any>('/auth/login/', { method: 'POST', body: { email, password, otp: otp || undefined } })
      setTokens(data.access, data.refresh)
      localStorage.setItem('user', JSON.stringify(data.user))
      setUser(data.user)
      return { user: data.user }
    } catch (err: any) {
      const data = err?.data
      if (data?.mfa_required) return { mfa_required: true, detail: data.detail }
      throw err
    }
  }, [])

  const logout = useCallback(async () => {
    const refresh = localStorage.getItem('refresh')
    try {
      await api('/auth/logout/', { method: 'POST', body: { refresh } })
    } catch {
      /* ignore */
    }
    clearTokens()
    setUser(null)
  }, [])

  const hasPerm = useCallback(
    (code: string) => {
      if (!user) return false
      return user.permissions.includes('*') || user.permissions.includes(code)
    },
    [user],
  )

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, logout, refreshUser, hasPerm, isAgent: !!user && user.role !== 'requester' }),
    [user, loading, login, logout, refreshUser, hasPerm],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth doit être utilisé dans AuthProvider')
  return ctx
}
