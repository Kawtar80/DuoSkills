import { useState } from 'react'
import { useAuth } from '../auth/AuthContext.jsx'
import { useT } from '../i18n.jsx'

const ROLES = ['student', 'recommender']
const MIN_PASSWORD = 8 // règle de A (schemas/common.py : Password)

// Traduit une ApiError de A en message pour l'utilisateur.
function errorMessage(err, mode, t) {
  if (err.status === 0) return t('auth.error.network')
  if (mode === 'login' && err.status === 401) return t('auth.error.credentials')
  if (mode === 'register' && err.status === 409) return t('auth.error.exists')
  if (err.status === 422) return t('auth.error.invalid')
  return t('common.error')
}

// Messages par champ pour une 422 (les messages bruts de FastAPI sont en anglais).
function fieldMessages(err, t) {
  const out = {}
  for (const field of Object.keys(err?.fieldErrors || {})) {
    if (['name', 'email', 'password'].includes(field)) out[field] = t(`auth.field.${field}.invalid`)
  }
  return out
}

export default function Auth() {
  const { t } = useT()
  const { login, register, notice } = useAuth()
  const [mode, setMode] = useState('login') // 'login' | 'register'
  const [role, setRole] = useState('student')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState({})

  function switchMode(next) {
    setMode(next)
    setError('')
    setFields({})
  }

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setFields({})
    try {
      if (mode === 'login') await login({ email: email.trim(), password, role })
      else await register({ role, name: name.trim(), email: email.trim(), password })
    } catch (err) {
      setError(errorMessage(err, mode, t))
      setFields(fieldMessages(err, t))
      setBusy(false)
    }
  }

  return (
    <main className="card" aria-labelledby="auth-title">
      <h2 id="auth-title">{t(mode === 'login' ? 'auth.loginTitle' : 'auth.registerTitle')}</h2>

      {notice === 'expired' && (
        <p className="state" role="status">
          {t('auth.expired')}
        </p>
      )}

      <form className="form" onSubmit={submit}>
        <div className="seg" role="group" aria-label={t('auth.role')}>
          {ROLES.map((r) => (
            <button
              key={r}
              type="button"
              aria-pressed={role === r}
              className={role === r ? 'on' : ''}
              onClick={() => setRole(r)}
            >
              {t(`auth.role.${r}`)}
            </button>
          ))}
        </div>
        {mode === 'register' && role === 'recommender' && <p className="hint">{t('auth.recommenderHint')}</p>}

        {mode === 'register' && (
          <label className="field">
            <span>{t('auth.name')}</span>
            <input
              type="text"
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={120}
              required
            />
            {fields.name && <span className="inline-error">{fields.name}</span>}
          </label>
        )}

        <label className="field">
          <span>{t('auth.email')}</span>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            maxLength={254}
            required
          />
          {fields.email && <span className="inline-error">{fields.email}</span>}
        </label>

        <label className="field">
          <span>{t('auth.password')}</span>
          <input
            type="password"
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={mode === 'register' ? MIN_PASSWORD : undefined}
            maxLength={128}
            required
          />
          {mode === 'register' && !fields.password && <span className="hint">{t('auth.passwordHint')}</span>}
          {fields.password && <span className="inline-error">{fields.password}</span>}
        </label>

        {error && (
          <p className="inline-error" role="alert">
            {error}
          </p>
        )}

        <button type="submit" className="btn wide" disabled={busy}>
          {busy ? t('common.loading') : t(mode === 'login' ? 'auth.login' : 'auth.register')}
        </button>
      </form>

      <button
        type="button"
        className="btn ghost wide"
        onClick={() => switchMode(mode === 'login' ? 'register' : 'login')}
      >
        {t(mode === 'login' ? 'auth.toRegister' : 'auth.toLogin')}
      </button>
    </main>
  )
}
