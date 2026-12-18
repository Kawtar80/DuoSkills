import { useCallback, useEffect, useRef, useState } from 'react'
import { skillsApi } from '../api/index.js'
import { useT } from '../i18n.jsx'
import { Loading, ErrorBox, Empty } from '../components/States.jsx'
import { LEVELS, LevelDots, ScoreBar } from '../components/Meter.jsx'
import Sheet from '../components/Sheet.jsx'

// Étape « Prouver » en mode réel : uniquement les données du backend A
// (GET /students/me/skills). Le score et son détail sont affichés tels que A les
// calcule ; aucun calcul n'est refait ici.

function errorText(err, t, context) {
  if (err?.status === 0) return t('auth.error.network')
  if (err?.status === 403) return t('skills.error.forbidden')
  if (context === 'add' && err?.status === 409) return t('skills.add.already')
  if (context === 'add' && err?.status === 404) return t('skills.add.notFound')
  if (err?.status === 422) return t('auth.error.invalid')
  return t('common.error')
}

function TrustDetails({ trust }) {
  const { t } = useT()
  const rows = [
    {
      key: 'verified',
      text: t('trust.verified', { n: trust.verifying_recommender_count, e: trust.verified_evidence_count }),
      points: trust.verified_evidence_points,
    },
    {
      key: 'endorsed',
      text: t('trust.endorsed', { n: trust.endorsing_recommender_count }),
      points: trust.endorsement_points,
    },
    {
      key: 'self',
      text: t('trust.self', { n: trust.self_declared_evidence_count }),
      points: trust.self_declared_points,
    },
  ]
  return (
    <details className="trust-details">
      <summary>{t('trust.details')}</summary>
      <ul className="trust-rows">
        {rows.map((r) => (
          <li key={r.key}>
            <span>{r.text}</span>
            <strong>{t('trust.points', { p: r.points })}</strong>
          </li>
        ))}
      </ul>
      <p className="meta">
        {t('trust.pending', { n: trust.pending_evidence_count })} · {t('trust.rejected', { n: trust.rejected_evidence_count })}
      </p>
      {trust.verified_by.length > 0 && (
        <p className="meta">
          {t('trust.verifiedBy')} {trust.verified_by.map((r) => r.name).join(', ')}
        </p>
      )}
      {trust.endorsed_by.length > 0 && (
        <p className="meta">
          {t('trust.endorsedBy')} {trust.endorsed_by.map((r) => r.name).join(', ')}
        </p>
      )}
      <p className="meta">
        <span className="label">{t('trust.formula')}</span>{' '}
        <span lang="en">{trust.explanation}</span>
      </p>
      <p className="hint">{t('trust.disclaimer')}</p>
    </details>
  )
}

export function SkillCard({ item }) {
  const { t } = useT()
  const { skill, level, trust } = item
  return (
    <article className="skill-card">
      <h3>{skill.name}</h3>
      {skill.category && <p className="meta">{skill.category}</p>}
      <div className="row">
        <span className="label">{t('skills.level')}</span>
        <LevelDots level={level} label={t('skills.level')} text={t(`level.${level}`)} />
      </div>
      <div className="row">
        <span className="label">{t('skills.confidence')}</span>
        <ScoreBar value={trust.confidence_score} label={t('skills.confidence')} />
      </div>
      <TrustDetails trust={trust} />
    </article>
  )
}

function AddSkillForm({ ownedIds, onClose, onAdded }) {
  const { t } = useT()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [searching, setSearching] = useState(false)
  const [selected, setSelected] = useState(null) // SkillOut
  const [level, setLevel] = useState('BEGINNER')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const latest = useRef(0)

  const search = useCallback(async (text) => {
    const id = ++latest.current
    setSearching(true)
    try {
      const page = await skillsApi.searchCatalog({ search: text.trim() || undefined, limit: 20 })
      if (id === latest.current) setResults(page.items)
    } catch (err) {
      if (id === latest.current) setError(errorText(err, t))
    } finally {
      if (id === latest.current) setSearching(false)
    }
  }, [t])

  useEffect(() => {
    const timer = setTimeout(() => search(query), 300)
    return () => clearTimeout(timer)
  }, [query, search])

  const name = query.trim()
  const exact = results.some((s) => s.name.toLowerCase() === name.toLowerCase())

  async function createInCatalog() {
    setBusy(true)
    setError('')
    try {
      const skill = await skillsApi.createCatalogSkill({ name })
      setResults((r) => [skill, ...r])
      setSelected(skill)
    } catch (err) {
      // 409 : elle existe déjà (autre casse, ou créée entre-temps) : on relance la recherche.
      if (err.status === 409) {
        setError(t('skills.add.existsCatalog'))
        search(name)
      } else setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  async function submit(e) {
    e.preventDefault()
    if (!selected) return
    setBusy(true)
    setError('')
    try {
      await skillsApi.addMine({ skillId: selected.skill_id, level })
      onAdded()
    } catch (err) {
      setError(errorText(err, t, 'add'))
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{t('skills.add.search')}</span>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t('skills.add.placeholder')}
          maxLength={120}
        />
      </label>

      {searching && <p className="hint">{t('common.loading')}</p>}
      {!searching && results.length === 0 && <p className="hint">{t('skills.add.noResult')}</p>}

      {results.length > 0 && (
        <fieldset className="choices">
          <legend>{t('skills.add.choose')}</legend>
          {results.map((s) => {
            const owned = ownedIds.has(s.skill_id)
            const on = selected?.skill_id === s.skill_id
            return (
              <label key={s.skill_id} className={on ? 'choice on' : 'choice'}>
                <input
                  type="radio"
                  name="skill"
                  checked={on}
                  disabled={owned}
                  onChange={() => setSelected(s)}
                />
                {s.name}
                {s.category ? ` · ${s.category}` : ''}
                {owned ? ` (${t('skills.add.owned')})` : ''}
              </label>
            )
          })}
        </fieldset>
      )}

      {name && !exact && !searching && (
        <button type="button" className="btn ghost wide" onClick={createInCatalog} disabled={busy}>
          {t('skills.add.create', { name })}
        </button>
      )}

      <fieldset className="choices">
        <legend>{t('skills.add.level')}</legend>
        {LEVELS.map((l) => (
          <label key={l} className={level === l ? 'choice on' : 'choice'}>
            <input type="radio" name="level" checked={level === l} onChange={() => setLevel(l)} />
            {t(`level.${l}`)}
          </label>
        ))}
      </fieldset>
      <p className="hint">{t('trust.levelNote')}</p>

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={onClose}>
          {t('common.cancel')}
        </button>
        <button type="submit" className="btn" disabled={busy || !selected}>
          {t('skills.add.submit')}
        </button>
      </div>
    </form>
  )
}

export default function MySkills({ active, version, onChanged }) {
  const { t } = useT()
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [skills, setSkills] = useState([])
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setStatus((s) => (s === 'ok' ? s : 'loading')) // rechargement : la liste reste affichée
    try {
      setSkills(await skillsApi.listMine())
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

  const close = useCallback(() => setAdding(false), [])

  return (
    <section className="card" aria-labelledby="my-skills-title">
      <h2 id="my-skills-title">{t('skills.title')}</h2>

      {notice && (
        <p className="state ok" role="status">
          {notice}
        </p>
      )}
      {status === 'loading' && <Loading />}
      {status === 'error' && <ErrorBox message={error} onRetry={load} />}
      {status === 'ok' && skills.length === 0 && (
        <Empty message={t('skills.emptyReal')} actionLabel={t('skills.add.open')} onAction={() => setAdding(true)} />
      )}
      {status === 'ok' && skills.length > 0 && (
        <>
          {skills.map((item) => (
            <SkillCard key={item.skill.skill_id} item={item} />
          ))}
          <button type="button" className="btn wide" onClick={() => setAdding(true)}>
            {t('skills.add.open')}
          </button>
        </>
      )}

      {adding && (
        <Sheet title={t('skills.add.title')} onClose={close}>
          <AddSkillForm
            ownedIds={new Set(skills.map((s) => s.skill.skill_id))}
            onClose={close}
            onAdded={() => {
              close()
              setNotice(t('skills.add.done'))
              // Une nouvelle compétence peut être liée aux expériences : le parent recharge les deux sections.
              if (onChanged) onChanged()
              else load()
            }}
          />
        </Sheet>
      )}
    </section>
  )
}
