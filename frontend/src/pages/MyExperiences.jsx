import { useCallback, useEffect, useState } from 'react'
import { evidencesApi, experiencesApi, skillsApi } from '../api/index.js'
import { useT } from '../i18n.jsx'
import { Loading, ErrorBox, Empty } from '../components/States.jsx'
import Sheet from '../components/Sheet.jsx'

// Étape « Prouver » en mode réel : expériences de l'élève, compétences qu'elles
// démontrent et preuves associées (routes /experiences et /evidences de A).
// Les règles (propriété, verrouillage après soumission) sont appliquées par A ;
// l'interface ne fait que les refléter et affiche les refus du serveur.

// Valeurs acceptées par A (schemas/common.py::EvidenceType).
const EVIDENCE_TYPES = ['DOCUMENTARY', 'DIGITAL_LINK', 'PHYSICAL_ARTIFACT', 'THIRD_PARTY_CONFIRMATION', 'OTHER']

function errorText(err, t, context) {
  if (err?.status === 0) return t('auth.error.network')
  if (err?.status === 403) return t('skills.error.forbidden')
  if (err?.status === 404) return t('exp.error.notFound')
  if (err?.status === 409) return context === 'link' ? t('exp.error.linkConflict') : t('exp.error.locked')
  if (err?.status === 422) return t('auth.error.invalid')
  return t('common.error')
}

function formatDate(iso, lang) {
  // Dates ISO « AAAA-MM-JJ » renvoyées par A : affichées sans décalage de fuseau.
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString(lang === 'en' ? 'en-GB' : 'fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export function Period({ start, end }) {
  const { t, lang } = useT()
  if (start && end) return <p className="meta">{t('exp.period', { from: formatDate(start, lang), to: formatDate(end, lang) })}</p>
  if (start) return <p className="meta">{t('exp.since', { from: formatDate(start, lang) })}</p>
  if (end) return <p className="meta">{t('exp.until', { to: formatDate(end, lang) })}</p>
  return null
}

export function EvidenceStatus({ status }) {
  const { t } = useT()
  return <span className={`badge status-${status.toLowerCase()}`}>{t(`evidence.status.${status}`)}</span>
}

function ExperienceForm({ onClose, onCreated }) {
  const { t } = useT()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  // Simple confort de saisie : A refuse de toute façon une fin antérieure au début (422).
  const badDates = startDate && endDate && endDate < startDate

  async function submit(e) {
    e.preventDefault()
    if (!title.trim() || badDates) return
    setBusy(true)
    setError('')
    setFieldErrors({})
    try {
      await experiencesApi.create({ title: title.trim(), description: description.trim(), startDate, endDate })
      onCreated()
    } catch (err) {
      setError(errorText(err, t))
      setFieldErrors(err.fieldErrors || {})
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{t('exp.form.title')}</span>
        <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />
        {fieldErrors.title && <small className="inline-error">{t('exp.form.titleError')}</small>}
      </label>
      <label className="field">
        <span>{t('exp.form.description')}</span>
        <textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000} />
      </label>
      <div className="date-row">
        <label className="field">
          <span>{t('exp.form.start')}</span>
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </label>
        <label className="field">
          <span>{t('exp.form.end')}</span>
          <input type="date" value={endDate} min={startDate || undefined} onChange={(e) => setEndDate(e.target.value)} />
        </label>
      </div>
      {badDates && <p className="inline-error">{t('exp.form.datesError')}</p>}
      <p className="hint">{t('exp.form.hint')}</p>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={onClose}>
          {t('common.cancel')}
        </button>
        <button type="submit" className="btn" disabled={busy || !title.trim() || badDates}>
          {t('exp.form.submit')}
        </button>
      </div>
    </form>
  )
}

function EvidenceForm({ experience, onClose, onCreated }) {
  const { t } = useT()
  const [type, setType] = useState('DOCUMENTARY')
  const [description, setDescription] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await evidencesApi.create({
        experienceId: experience.experience_id,
        evidenceType: type,
        description: description.trim(),
      })
      onCreated()
    } catch (err) {
      setError(errorText(err, t))
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <p className="meta">{t('evidence.form.for', { title: experience.title })}</p>
      <fieldset className="choices">
        <legend>{t('evidence.form.type')}</legend>
        {EVIDENCE_TYPES.map((value) => (
          <label key={value} className={type === value ? 'choice on' : 'choice'}>
            <input type="radio" name="evidence-type" checked={type === value} onChange={() => setType(value)} />
            {t(`evidence.type.${value}`)}
          </label>
        ))}
      </fieldset>
      <label className="field">
        <span>{t('evidence.form.description')}</span>
        <textarea
          rows={4}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          maxLength={5000}
          placeholder={t('evidence.form.placeholder')}
        />
      </label>
      <p className="hint">{t('evidence.form.hint')}</p>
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
          {t('evidence.form.submit')}
        </button>
      </div>
    </form>
  )
}

function ExperienceCard({ experience, evidences, mySkills, skillName, onChanged, onAddEvidence }) {
  const { t } = useT()
  const [toLink, setToLink] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // A verrouille une expérience dès qu'une de ses preuves est soumise à une vérification
  // (ou qu'une recommandation est finalisée, ce que cette page ne voit pas : A renvoie alors 409).
  const locked = evidences.some((e) => e.is_locked)
  const linkable = mySkills.filter((s) => !experience.skill_ids.includes(s.skill.skill_id))

  async function run(action, context) {
    setBusy(true)
    setError('')
    try {
      await action()
      setToLink('')
      onChanged()
    } catch (err) {
      setError(errorText(err, t, context))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="skill-card exp-card" aria-label={experience.title}>
      <h3>{experience.title}</h3>
      <Period start={experience.start_date} end={experience.end_date} />
      {experience.description && <p className="exp-description">{experience.description}</p>}
      {locked && <p className="hint">🔒 {t('exp.locked')}</p>}

      <div className="exp-section">
        <span className="label">{t('exp.skills')}</span>
        {experience.skill_ids.length === 0 ? (
          <p className="hint">{t('exp.noSkill')}</p>
        ) : (
          <ul className="chips">
            {experience.skill_ids.map((id) => (
              <li key={id} className="chip">
                {skillName(id)}
                {!locked && (
                  <button
                    type="button"
                    className="chip-remove"
                    aria-label={t('exp.unlink', { name: skillName(id) })}
                    disabled={busy}
                    onClick={() => run(() => experiencesApi.unlinkSkill(experience.experience_id, id), 'unlink')}
                  >
                    ×
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
        {!locked && linkable.length > 0 && (
          <div className="link-row">
            <select
              value={toLink}
              onChange={(e) => setToLink(e.target.value)}
              aria-label={t('exp.linkChoose')}
            >
              <option value="">{t('exp.linkChoose')}</option>
              {linkable.map((s) => (
                <option key={s.skill.skill_id} value={s.skill.skill_id}>
                  {s.skill.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn ghost"
              disabled={busy || !toLink}
              onClick={() => run(() => experiencesApi.linkSkill(experience.experience_id, Number(toLink)), 'link')}
            >
              {t('exp.link')}
            </button>
          </div>
        )}
        {!locked && mySkills.length === 0 && <p className="hint">{t('exp.noOwnSkill')}</p>}
      </div>

      <div className="exp-section">
        <span className="label">{t('evidence.title')}</span>
        {evidences.length === 0 ? (
          <p className="hint">{t('evidence.empty')}</p>
        ) : (
          <ul className="evidence-list">
            {evidences.map((ev) => (
              <li key={ev.evidence_id} className="evidence">
                <div className="evidence-head">
                  <strong>{t(`evidence.type.${ev.evidence_type}`)}</strong>
                  <EvidenceStatus status={ev.verification_status} />
                </div>
                {ev.description && <p className="evidence-text">{ev.description}</p>}
                {ev.is_locked && <p className="hint">🔒 {t('evidence.locked')}</p>}
              </li>
            ))}
          </ul>
        )}
        <button type="button" className="btn ghost wide" onClick={onAddEvidence}>
          {t('evidence.add')}
        </button>
      </div>

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
    </article>
  )
}

export default function MyExperiences({ active, version, onChanged }) {
  const { t } = useT()
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [data, setData] = useState({ experiences: [], evidences: [], mySkills: [], names: {} })
  const [sheet, setSheet] = useState(null) // { kind: 'experience' } | { kind: 'evidence', experience }
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setStatus((s) => (s === 'ok' ? s : 'loading'))
    try {
      const [experiences, evidences, mySkills] = await Promise.all([
        experiencesApi.listMine(),
        evidencesApi.listMine(),
        skillsApi.listMine(),
      ])
      const names = Object.fromEntries(mySkills.map((s) => [s.skill.skill_id, s.skill.name]))
      // Compétence liée mais absente du profil de l'élève : son nom vient du catalogue.
      const missing = [...new Set(experiences.flatMap((x) => x.skill_ids))].filter((id) => !(id in names))
      const found = await Promise.all(missing.map((id) => skillsApi.get(id).catch(() => null)))
      for (const skill of found) if (skill) names[skill.skill_id] = skill.name
      setData({ experiences, evidences, mySkills, names })
      setStatus('ok')
    } catch (err) {
      // 401 : la session est effacée par apiRequest et l'écran de connexion s'affiche.
      setError(errorText(err, t))
      setStatus('error')
    }
  }, [t])

  useEffect(() => {
    if (active) load()
  }, [active, version, load])

  const close = useCallback(() => setSheet(null), [])
  const changed = useCallback(
    (message) => {
      if (message) setNotice(message)
      // Le score des compétences dépend des preuves : le parent recharge les deux sections.
      if (onChanged) onChanged()
      else load()
    },
    [load, onChanged]
  )
  const skillName = (id) => data.names[id] ?? t('exp.skillUnknown', { id })

  return (
    <section className="card" aria-labelledby="my-exp-title">
      <h2 id="my-exp-title">{t('exp.title')}</h2>

      {notice && (
        <p className="state ok" role="status">
          {notice}
        </p>
      )}
      {status === 'loading' && <Loading />}
      {status === 'error' && <ErrorBox message={error} onRetry={load} />}
      {status === 'ok' && data.experiences.length === 0 && (
        <Empty message={t('exp.empty')} actionLabel={t('exp.add')} onAction={() => setSheet({ kind: 'experience' })} />
      )}
      {status === 'ok' && data.experiences.length > 0 && (
        <>
          {data.experiences.map((x) => (
            <ExperienceCard
              key={x.experience_id}
              experience={x}
              evidences={data.evidences.filter((e) => e.experience_id === x.experience_id)}
              mySkills={data.mySkills}
              skillName={skillName}
              onChanged={() => changed('')}
              onAddEvidence={() => setSheet({ kind: 'evidence', experience: x })}
            />
          ))}
          <button type="button" className="btn wide" onClick={() => setSheet({ kind: 'experience' })}>
            {t('exp.add')}
          </button>
        </>
      )}

      {sheet?.kind === 'experience' && (
        <Sheet title={t('exp.form.heading')} onClose={close}>
          <ExperienceForm
            onClose={close}
            onCreated={() => {
              close()
              changed(t('exp.created'))
            }}
          />
        </Sheet>
      )}
      {sheet?.kind === 'evidence' && (
        <Sheet title={t('evidence.form.heading')} onClose={close}>
          <EvidenceForm
            experience={sheet.experience}
            onClose={close}
            onCreated={() => {
              close()
              changed(t('evidence.created'))
            }}
          />
        </Sheet>
      )}
    </section>
  )
}
