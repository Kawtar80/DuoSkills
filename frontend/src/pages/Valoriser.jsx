import { useState } from 'react'
import api, { getSessionId } from '../api/index.js'
import { useT } from '../i18n.jsx'
import { ErrorBox } from '../components/States.jsx'

// Version minimale : l'écran de résultat du CV (copier, PDF…) est une tâche de C.
export default function Valoriser() {
  const { t, lang } = useT()
  const [status, setStatus] = useState('idle')
  const [text, setText] = useState('')
  const [copied, setCopied] = useState(false)

  async function generate() {
    setStatus('loading')
    setCopied(false)
    try {
      const res = await api.generateCv({ sessionId: getSessionId(), lang })
      setText(res.text || '')
      setStatus('ok')
    } catch {
      setStatus('error')
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
    } catch {
      /* copie impossible */
    }
  }

  return (
    <section className="card" aria-labelledby="cv-title">
      <h2 id="cv-title">{t('cv.title')}</h2>
      <p>{t('cv.intro')}</p>
      <button type="button" className="btn wide" onClick={generate} disabled={status === 'loading'}>
        {status === 'loading' ? t('cv.generating') : t('cv.generate')}
      </button>

      {status === 'error' && <ErrorBox onRetry={generate} />}
      {status === 'ok' && !text && <p className="state">{t('cv.none')}</p>}
      {status === 'ok' && text && (
        <div className="cv-result">
          <h3>{t('cv.result')}</h3>
          <pre dir="auto">{text}</pre>
          <button type="button" className="btn ghost" onClick={copy}>
            {copied ? t('common.copied') : t('common.copy')}
          </button>
        </div>
      )}
    </section>
  )
}
