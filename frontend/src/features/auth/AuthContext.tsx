/** Holds the signed-in user and exposes login/register/logout to the app. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, SESSION_EXPIRED_EVENT, tokenStore, type User } from '../../services/api'

interface AuthState {
  user: User | null
  /** True after the server rejected our session; the login page explains why. */
  sessionExpired: boolean
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (fullName: string, email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => tokenStore.get() !== null)
  const [sessionExpired, setSessionExpired] = useState(false)

  useEffect(() => {
    const onExpired = () => { setUser(null); setSessionExpired(true) }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [])

  // Restore the session from a stored token on first load.
  useEffect(() => {
    if (!tokenStore.get()) return
    api.me()
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    tokenStore.set(res.access_token)
    setUser(res.user)
    setSessionExpired(false)
  }, [])

  const register = useCallback(async (fullName: string, email: string, password: string) => {
    const res = await api.register(fullName, email, password)
    tokenStore.set(res.access_token)
    setUser(res.user)
    setSessionExpired(false)
  }, [])

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, sessionExpired, loading, login, register, logout }), [user, sessionExpired, loading, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
