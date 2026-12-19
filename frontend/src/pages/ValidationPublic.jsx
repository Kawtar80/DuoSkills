import { useEffect, useState } from 'react'
import api from '../api/index.js'
import { useT } from '../i18n.jsx'
import LangSwitch from '../components/LangSwitch.jsx'
import { Loading, ErrorBox } from '../components/States.jsx'

// Page publique ouverte par le proche / l'encadrant / l'institution via /v/{token}.
export default function ValidationPublic({ token }) {
  const { t, lang } = useT()
  const [status, setStatus] = useState('loading') // loading | ready | invalid | done | thanks | error
  const [data, setData] = useState(null)
  const [comment, setComment] = useState('')
  const [decision, setDecision] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let alive = true
    api
      .getValidation({ token })
      .then((d) => {
        if (!alive) return
        setData(d)
        setStatus(d.status === 'pending' ? 'ready' : 'done')
      })
      .catch((err) => alive && setStatus(err.status === 404 ? 'invalid' : 'error'))
    return () => {
      alive = false
    }
  }, [token])

  async function submit(choice) {
    setBusy(true)
    try {
      await api.submitValidation({ token, decision: choice, comment: comment.trim() })
      setDecision(choice)
      setStatus('thanks')
    } catch (err) {
      setStatus(err.status === 409 ? 'done' : 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app">
      <header className="header">
        <div className="logo" aria-hidden="true">D</div>
        <h1>Duo<span>Skills</span></h1>
        <LangSwitch />
        <p className="tagline">{t('app.tagline')}</p>
      </header>

      <main className="card">
        {status === 'loading' && <Loading />}
        {status === 'invalid' && <p className="state state-error" role="alert">{t('pub.invalid')}</p>}
        {status === 'done' && <p className="state" role="status">{t('pub.done')}</p>}
        {status === 'error' && <ErrorBox onRetry={() => (data ? setStatus('ready') : window.location.reload())} />}
        {status === 'thanks' && (
          <p className="state ok" role="status">
            <svg className="check" viewBox="0 0 84 84" aria-hidden="true">
              <circle cx="42" cy="42" r="40" />
              <path d="M26 43l11 11 21-23" />
            </svg>
            {decision === 'confirm' ? t('pub.thanksConfirm') : t('pub.thanksRefuse')}
          </p>
        )}

        {status === 'ready' && data && (
          <>
            <h2>{t('pub.title')}</h2>
            <p className="hint">{t('pub.noAccount')}</p>

            <div className="skill-card">
              <span className="label">{t('pub.skill')}</span>
              <h3>{data.competence.name[lang] || data.competence.name.fr}</h3>
              {data.competence.evidence_quote && (
                <blockquote dir="auto">
                  <span className="label">{t('pub.story')}</span>
                  {data.competence.evidence_quote}
                </blockquote>
              )}
            </div>

            <label className="field">
              <span>{t('pub.comment')}</span>
              <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} dir="auto" />
            </label>

            <div className="actions stack">
              <button type="button" className="btn wide" disabled={busy} onClick={() => submit('confirm')}>
                {t('pub.confirm')}
              </button>
              <button type="button" className="btn ghost wide" disabled={busy} onClick={() => submit('refuse')}>
                {t('pub.refuse')}
              </button>
            </div>
            <p className="hint">{t('pub.privacy')}</p>
          </>
        )}
      </main>
    </div>
  )
}
