import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authApi, setUnauthorizedHandler, tokenStore } from './api'
import { applyTheme } from './theme'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))

  const clear = useCallback(() => { tokenStore.clear(); setUser(null) }, [])

  useEffect(() => {
    setUnauthorizedHandler(clear)
    if (!tokenStore.get()) return
    authApi.me()
      .then((u) => { setUser(u); applyTheme(u.theme) })
      .catch(() => clear())
      .finally(() => setLoading(false))
  }, [clear])

  const accept = useCallback((res) => {
    tokenStore.set(res.access_token)
    setUser(res.user)
    applyTheme(res.user.theme)
    return res.user
  }, [])

  const value = useMemo(() => ({
    user,
    loading,
    setUser,
    login: async (email, password) => accept(await authApi.login({ email, password })),
    register: async (body) => accept(await authApi.register(body)),
    logout: async () => {
      try { await authApi.logout() } catch { /* token may already be invalid */ }
      clear()
    },
  }), [user, loading, accept, clear])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
