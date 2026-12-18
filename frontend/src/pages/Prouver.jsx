import { useCallback, useEffect, useState } from 'react'
import api, { getSessionId } from '../api/index.js'
import { useT } from '../i18n.jsx'
import { Loading, ErrorBox, Empty } from '../components/States.jsx'
import { Meter, Stars } from '../components/Meter.jsx'
import Sheet from '../components/Sheet.jsx'

const ROLES = ['proche', 'encadrant', 'institution']

function ProofForm({ competence, onClose, onSaved }) {
  const { t } = useT()
  const [type, setType] = useState('link')
  const [value, setValue] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()
    if (!value.trim()) return
    setBusy(true)
    setError('')
    try {
      await api.addProof({
        sessionId: getSessionId(),
        competenceId: competence.id,
        type,
        value: value.trim(),
      })
      onSaved()
    } catch {
      setError(t('common.error'))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="form">
      <div className="seg" role="group" aria-label={t('proof.title')}>
        {['link', 'text'].map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={type === k}
            className={type === k ? 'on' : ''}
            onClick={() => setType(k)}
          >
            {t(`proof.${k}`)}
          </button>
        ))}
      </div>
      {type === 'link' ? (
        <input
          type="url"
          aria-label={t('proof.link')}
          placeholder={t('proof.linkPlaceholder')}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          required
        />
      ) : (
        <textarea
          rows={4}
          aria-label={t('proof.text')}
          placeholder={t('proof.textPlaceholder')}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          dir="auto"
          required
        />
      )}
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={onClose}>
          {t('common.cancel')}
        </button>
        <button type="submit" className="btn" disabled={busy || !value.trim()}>
          {t('proof.save')}
        </button>
      </div>
    </form>
  )
}

function ValidationForm({ competence, onClose, onCreated }) {
  const { t, lang } = useT()
  const [role, setRole] = useState('proche')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [link, setLink] = useState(null)
  const [copied, setCopied] = useState(false)

  async function create(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api.requestValidation({
        sessionId: getSessionId(),
        competenceId: competence.id,
        role,
      })
      setLink(`${res.url}?lang=${lang}`)
      onCreated()
    } catch {
      setError(t('common.error'))
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
    } catch {
      /* copie impossible : l'élève peut sélectionner le lien à la main */
    }
  }

  if (link) {
    const wa = `https://wa.me/?text=${encodeURIComponent(`${t('val.message')} ${link}`)}`
    return (
      <div className="form">
        <p>{t('val.ready')}</p>
        <input type="text" readOnly value={link} aria-label={t('val.ready')} onFocus={(e) => e.target.select()} />
        <div className="actions">
          <button type="button" className="btn ghost" onClick={copy}>
            {copied ? t('common.copied') : t('common.copy')}
          </button>
          <a className="btn" href={wa} target="_blank" rel="noopener noreferrer">
            {t('val.whatsapp')}
          </a>
        </div>
        <button type="button" className="btn ghost wide" onClick={onClose}>
          {t('val.close')}
        </button>
      </div>
    )
  }

  return (
    <form onSubmit={create} className="form">
      <fieldset className="choices">
        <legend>{t('val.who')}</legend>
        {ROLES.map((r) => (
          <label key={r} className={role === r ? 'choice on' : 'choice'}>
            <input type="radio" name="role" checked={role === r} onChange={() => setRole(r)} />
            {t(`val.role.${r}`)}
          </label>
        ))}
      </fieldset>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={onClose}>
          {t('common.cancel')}
        </button>
        <button type="submit" className="btn" disabled={busy}>
          {t('val.create')}
        </button>
      </div>
    </form>
  )
}

function SkillCard({ c, onProof, onValidate }) {
  const { t, lang } = useT()
  const confirmed = c.validations.filter((v) => v.status === 'confirmed').length
  const pending = c.validations.filter((v) => v.status === 'pending').length
  return (
    <article className="skill-card">
      <h3>{c.name[lang] || c.name.fr}</h3>
      <div className="row">
        <span className="label">{t('skills.level')}</span>
        <Stars value={c.level} label={t('skills.level')} />
      </div>
      <div className="row">
        <span className="label">{t('skills.confidence')}</span>
        <Meter value={c.score} label={t('skills.confidence')} />
        <strong className="conf-text">{t(`conf.${c.score}`)}</strong>
      </div>
      <p className="meta">
        {c.proofs.length} {t('skills.proofs')} · {confirmed} {t('skills.validations')}
        {pending > 0 ? ` · ${pending} ${t('skills.pending')}` : ''}
      </p>
      {c.evidence_quote && (
        <blockquote dir="auto">
          <span className="label">{t('skills.quote')}</span>
          {c.evidence_quote}
        </blockquote>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={() => onProof(c)}>
          {t('skills.addProof')}
        </button>
        <button type="button" className="btn" onClick={() => onValidate(c)}>
          {t('skills.askValidation')}
        </button>
      </div>
    </article>
  )
}

export default function Prouver({ active, goChat }) {
  const { t } = useT()
  const [status, setStatus] = useState('loading')
  const [skills, setSkills] = useState([])
  const [sheet, setSheet] = useState(null) // { kind: 'proof' | 'validation', competence }
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setStatus('loading')
    try {
      const { competences } = await api.getProfile({ sessionId: getSessionId() })
      setSkills(competences)
      setStatus('ok')
    } catch {
      setStatus('error')
    }
  }, [])

  useEffect(() => {
    if (active) load()
  }, [active, load])

  const close = useCallback(() => setSheet(null), [])

  return (
    <section className="card" aria-labelledby="skills-title">
      <h2 id="skills-title">{t('skills.title')}</h2>

      {notice && (
        <p className="state ok" role="status">
          {notice}
        </p>
      )}
      {status === 'loading' && <Loading />}
      {status === 'error' && <ErrorBox onRetry={load} />}
      {status === 'ok' && skills.length === 0 && (
        <Empty message={t('skills.empty')} actionLabel={t('skills.goChat')} onAction={goChat} />
      )}
      {status === 'ok' &&
        skills.map((c) => (
          <SkillCard
            key={c.id}
            c={c}
            onProof={(competence) => setSheet({ kind: 'proof', competence })}
            onValidate={(competence) => setSheet({ kind: 'validation', competence })}
          />
        ))}

      {sheet?.kind === 'proof' && (
        <Sheet title={t('proof.title')} onClose={close}>
          <ProofForm
            competence={sheet.competence}
            onClose={close}
            onSaved={() => {
              close()
              setNotice(t('proof.saved'))
              load()
            }}
          />
        </Sheet>
      )}
      {sheet?.kind === 'validation' && (
        <Sheet title={t('val.title')} onClose={() => { close(); load() }}>
          <ValidationForm competence={sheet.competence} onClose={() => { close(); load() }} onCreated={() => {}} />
        </Sheet>
      )}
    </section>
  )
}
