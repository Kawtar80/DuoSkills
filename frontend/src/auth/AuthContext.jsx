import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authApi, useMock } from '../api/index.js'
import { clearSession, getSession, onSessionChange, saveSession } from '../api/session.js'

// status :
//   'mock'           mode démo : pas de compte, pas de backend
//   'checking'       vérification d'une session existante (GET /accounts/me)
//   'anonymous'      non connecté
//   'authenticated'  connecté, `account` = réponse de GET /accounts/me
//   'unreachable'    session présente mais backend injoignable
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [state, setState] = useState(() => ({
    status: useMock ? 'mock' : getSession() ? 'checking' : 'anonymous',
    account: null,
    notice: '', // 'expired' quand la session a été fermée par le backend ou par l'expiration
  }))

  const loadAccount = useCallback(async () => {
    try {
      const account = await authApi.me()
      setState({ status: 'authenticated', account, notice: '' })
    } catch (err) {
      // 401 : la session a déjà été effacée par apiRequest ; sinon le backend est injoignable.
      if (err.status === 401) setState({ status: 'anonymous', account: null, notice: 'expired' })
      else setState((s) => ({ ...s, status: 'unreachable' }))
    }
  }, [])

  useEffect(() => {
    if (useMock) return undefined
    if (getSession()) loadAccount()
    return onSessionChange((reason) => {
      if (reason === 'login') return
      setState({ status: 'anonymous', account: null, notice: reason === 'logout' ? '' : 'expired' })
    })
  }, [loadAccount])

  /** POST /auth/login puis GET /accounts/me. Les erreurs (ApiError) remontent au formulaire. */
  const login = useCallback(async ({ email, password, role }) => {
    const token = await authApi.login({ email, password, role })
    saveSession(token)
    try {
      const account = await authApi.me()
      setState({ status: 'authenticated', account, notice: '' })
    } catch (err) {
      clearSession('logout')
      throw err
    }
  }, [])

  /** POST /auth/register/{role}, puis connexion automatique. */
  const register = useCallback(
    async ({ role, name, email, password }) => {
      await authApi.register({ role, name, email, password })
      await login({ email, password, role })
    },
    [login]
  )

  const logout = useCallback(() => clearSession('logout'), [])

  return (
    <AuthContext.Provider value={{ ...state, login, register, logout, retry: loadAccount }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
