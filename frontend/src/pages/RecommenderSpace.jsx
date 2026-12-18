import { useCallback, useEffect, useState } from 'react'
import { documentsApi, evidencesApi, experiencesApi, skillsApi, verificationsApi } from '../api/index.js'
import { useT } from '../i18n.jsx'
import { Loading, ErrorBox, Empty } from '../components/States.jsx'
import { Period } from './MyExperiences.jsx'
import { DocumentItem, JustificationForm, LazyDetails, SignatureItem, formatDateTime } from './MyVerifications.jsx'

// Espace du recommandeur connecté (mode réel) : les vérifications qui lui sont confiées
// (GET /verifications renvoie uniquement celles-ci). Toutes les règles restent celles de A :
// décisions, authenticité des documents et clôture sont refusées par A si elles ne sont pas permises.
// A n'expose pas le nom de l'élève au recommandeur : seul son identifiant est affiché.

const FILTERS = ['DRAFT', 'COMPLETED', 'CANCELLED', '']
const DECISIONS = ['ACCEPTED', 'NEEDS_INFO', 'REJECTED']
const AUTHENTICITY = ['AUTHENTIC', 'NOT_AUTHENTICATED', 'REJECTED']

function errorText(err, t, context) {
  if (err?.status === 0) return t('auth.error.network')
  if (err?.status === 403) return t('reco.error.forbidden')
  if (err?.status === 404) return t('exp.error.notFound')
  if (err?.status === 409) return context === 'complete' ? t('reco.error.complete') : t('verif.error.closed')
  if (err?.status === 422) return context === 'decision' ? t('reco.error.comment') : t('auth.error.invalid')
  return t('common.error')
}

const studentOf = (v) => v.evidences[0]?.submitted_by_student_id
const isFinal = (result) => result === 'ACCEPTED' || result === 'REJECTED'

function VerificationSummary({ verification: v, onOpen }) {
  const { t, lang } = useT()
  const decided = v.evidences.filter((e) => isFinal(e.result)).length
  return (
    <article className="skill-card verif-card" aria-label={t('reco.verificationN', { id: v.verification_id })}>
      <div className="evidence-head">
        <h3>{t('reco.verificationN', { id: v.verification_id })}</h3>
        <span className={`badge verif-${v.status.toLowerCase()}`}>{t(`verif.status.${v.status}`)}</span>
      </div>
      <p className="meta">
        {t('reco.studentN', { id: studentOf(v) })} · {t('verif.created', { date: formatDateTime(v.created_at, lang) })}
      </p>
      <p>{t('reco.progress', { decided, total: v.evidences.length })}</p>
      <button type="button" className="btn ghost wide" onClick={onOpen}>
        {v.status === 'DRAFT' ? t('reco.review') : t('reco.view')}
      </button>
    </article>
  )
}

// Contrôles du recommandeur sur un document joint : intégrité (tout le temps) et authenticité (demande en cours).
function DocumentReview({ doc, setDoc, draft, onRecorded }) {
  const { t } = useT()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function checkIntegrity() {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await documentsApi.checkIntegrity(doc.document_id)
      setDoc({ ...doc, integrity_status: result.integrity_status })
      if (result.matches) setMessage(t('reco.doc.intact'))
      else setError(result.file_present ? t('reco.doc.altered') : t('reco.doc.missing'))
    } catch (err) {
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  async function setAuthenticity(status) {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      setDoc(await documentsApi.setAuthenticity(doc.document_id, status))
      setMessage(t('reco.doc.saved', { status: t(`doc.authenticity.${status}`) }))
      onRecorded()
    } catch (err) {
      // 409 : demande close, ou fichier altéré (A refuse alors d'authentifier et marque le document INVALID).
      const fresh = err?.status === 409 ? await documentsApi.get(doc.document_id).catch(() => null) : null
      if (fresh) setDoc(fresh)
      setError(fresh?.integrity_status === 'INVALID' ? t('reco.doc.cannotAuthenticate') : errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="doc-review">
      <button type="button" className="btn ghost small" onClick={checkIntegrity} disabled={busy}>
        {t('reco.doc.check')}
      </button>
      {draft && (
        <div className="seg-row" role="group" aria-label={t('doc.authenticity')}>
          {AUTHENTICITY.map((status) => (
            <button
              key={status}
              type="button"
              className={doc.authenticity_status === status ? 'btn small on' : 'btn ghost small'}
              aria-pressed={doc.authenticity_status === status}
              disabled={busy}
              onClick={() => setAuthenticity(status)}
            >
              {t(`reco.doc.mark.${status}`)}
            </button>
          ))}
        </div>
      )}
      {draft && <small className="hint">{t('reco.doc.hint')}</small>}
      {message && (
        <small className="ok-text" role="status">
          {message}
        </small>
      )}
      {error && (
        <small className="inline-error" role="alert">
          {error}
        </small>
      )}
    </div>
  )
}

function DecisionForm({ verificationId, link, onSaved }) {
  const { t } = useT()
  const [result, setResult] = useState(DECISIONS.includes(link.result) ? link.result : 'ACCEPTED')
  const [comment, setComment] = useState(link.decision_comment || '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const needsComment = result === 'REJECTED' && !comment.trim()

  async function submit(e) {
    e.preventDefault()
    if (needsComment) return
    setBusy(true)
    setError('')
    try {
      await verificationsApi.decide(verificationId, link.evidence_id, { result, comment: comment.trim() })
      onSaved(t('reco.decision.saved'))
    } catch (err) {
      setError(errorText(err, t, 'decision'))
      setBusy(false)
    }
  }

  return (
    <form className="form decision-form" onSubmit={submit}>
      <fieldset className="choices compact">
        <legend>{t('reco.decision.title')}</legend>
        {DECISIONS.map((value) => (
          <label key={value} className={result === value ? 'choice on' : 'choice'}>
            <input type="radio" name={`decision-${link.evidence_id}`} checked={result === value} onChange={() => setResult(value)} />
            {t(`reco.decision.${value}`)}
          </label>
        ))}
      </fieldset>
      <label className="field">
        <span>{result === 'REJECTED' ? t('reco.decision.commentRequired') : t('reco.decision.comment')}</span>
        <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} />
      </label>
      {result === 'NEEDS_INFO' && <small className="hint">{t('reco.decision.needsInfoHint')}</small>}
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="btn" disabled={busy || needsComment}>
        {t('reco.decision.submit')}
      </button>
    </form>
  )
}

function JustificationList({ items, studentLabel, draft, onRecorded }) {
  const { t, lang } = useT()
  return (
    <ul className="evidence-list">
      {items.map((j) => (
        <li key={j.justification_id} className="evidence">
          <div className="evidence-head">
            <strong>{t(`just.type.${j.justification_type}`)}</strong>
            <small className="meta">
              {j.creator_recommender_id ? t('verif.you') : studentLabel} · {formatDateTime(j.created_at, lang)}
            </small>
          </div>
          <p className="evidence-text">{j.description}</p>
          {j.document_ids.length > 0 && (
            <ul className="document-list">
              {j.document_ids.map((id) => (
                <DocumentItem
                  key={id}
                  documentId={id}
                  actions={(doc, setDoc) => <DocumentReview doc={doc} setDoc={setDoc} draft={draft} onRecorded={onRecorded} />}
                />
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  )
}

function ReviewVerification({ verificationId, onBack }) {
  const { t, lang } = useT()
  const [state, setState] = useState({ status: 'loading', data: null, error: '' })
  const [notice, setNotice] = useState('')
  const [historyKey, setHistoryKey] = useState(0)
  const [confirming, setConfirming] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState({ text: '', detail: '' })

  const load = useCallback(async () => {
    setState((s) => ({ ...s, status: s.data ? 'ok' : 'loading' }))
    try {
      const v = await verificationsApi.get(verificationId)
      const [evidences, justifications] = await Promise.all([
        Promise.all(v.evidences.map((e) => evidencesApi.get(e.evidence_id))),
        verificationsApi.justifications(verificationId),
      ])
      const experienceIds = [...new Set(evidences.map((e) => e.experience_id))]
      const experiences = await Promise.all(experienceIds.map((id) => experiencesApi.get(id)))
      const skillIds = [...new Set(experiences.flatMap((x) => x.skill_ids))]
      const skills = await Promise.all(skillIds.map((id) => skillsApi.get(id).catch(() => null)))
      setState({
        status: 'ok',
        error: '',
        data: {
          v,
          evidenceById: Object.fromEntries(evidences.map((e) => [e.evidence_id, e])),
          experienceById: Object.fromEntries(experiences.map((x) => [x.experience_id, x])),
          skillNames: Object.fromEntries(skills.filter(Boolean).map((s) => [s.skill_id, s.name])),
          justifications,
        },
      })
    } catch (err) {
      setState({ status: 'error', data: null, error: errorText(err, t) })
    }
  }, [verificationId, t])

  useEffect(() => {
    load()
  }, [load])

  const refresh = useCallback(
    (message) => {
      if (message) setNotice(message)
      setHistoryKey((k) => k + 1)
      load()
    },
    [load]
  )

  async function run(action, context, message) {
    setBusy(true)
    setActionError({ text: '', detail: '' })
    try {
      await action()
      setConfirming(false)
      setCancelling(false)
      refresh(message)
    } catch (err) {
      // Pour la clôture, A détaille en anglais les conditions manquantes : affichées telles quelles.
      // La confirmation se referme : le recommandeur corrige puis relance la clôture.
      setConfirming(false)
      setActionError({ text: errorText(err, t, context), detail: context === 'complete' ? err?.detail ?? '' : '' })
    } finally {
      setBusy(false)
    }
  }

  const loadHistory = useCallback(() => verificationsApi.history(verificationId), [verificationId])
  const loadSignatures = useCallback(() => verificationsApi.signatures(verificationId), [verificationId])

  if (state.status === 'loading') return <section className="card"><Loading /></section>
  if (state.status === 'error')
    return (
      <section className="card">
        <ErrorBox message={state.error} onRetry={load} />
        <button type="button" className="btn ghost wide" onClick={onBack}>
          {t('reco.back')}
        </button>
      </section>
    )

  const { v, evidenceById, experienceById, skillNames, justifications } = state.data
  const draft = v.status === 'DRAFT'
  const studentLabel = t('reco.studentN', { id: studentOf(v) })
  const undecided = v.evidences.filter((e) => !isFinal(e.result)).length
  const evidenceLabel = (id) => {
    const ev = evidenceById[id]
    return ev ? `${t(`evidence.type.${ev.evidence_type}`)}${ev.description ? ` · ${ev.description}` : ''}` : t('verif.evidenceN', { id })
  }
  const general = justifications.filter((j) => j.evidence_ids.length === 0)

  return (
    <section className="card" aria-labelledby="review-title">
      <button type="button" className="btn ghost small" onClick={onBack}>
        ← {t('reco.back')}
      </button>
      <div className="evidence-head">
        <h2 id="review-title">{t('reco.verificationN', { id: v.verification_id })}</h2>
        <span className={`badge verif-${v.status.toLowerCase()}`}>{t(`verif.status.${v.status}`)}</span>
      </div>
      <p className="meta">
        {studentLabel} · {t('verif.created', { date: formatDateTime(v.created_at, lang) })}
        {v.completed_at && ` · ${t('verif.completed', { date: formatDateTime(v.completed_at, lang) })}`}
      </p>
      <p className="hint">{t('reco.studentPrivacy')}</p>

      {notice && (
        <p className="state ok" role="status">
          {notice}
        </p>
      )}

      {v.evidences.map((link) => {
        const ev = evidenceById[link.evidence_id]
        const x = ev && experienceById[ev.experience_id]
        const related = justifications.filter((j) => j.evidence_ids.includes(link.evidence_id))
        return (
          <article key={link.evidence_id} className="skill-card review-evidence" aria-label={evidenceLabel(link.evidence_id)}>
            {x && (
              <div className="review-experience">
                <span className="label">{t('reco.experience')}</span>
                <h3>{x.title}</h3>
                <Period start={x.start_date} end={x.end_date} />
                {x.description && <p className="exp-description">{x.description}</p>}
                {x.skill_ids.length > 0 && (
                  <ul className="chips">
                    {x.skill_ids.map((id) => (
                      <li key={id} className="chip">
                        {skillNames[id] ?? t('exp.skillUnknown', { id })}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            <div className="exp-section">
              <div className="evidence-head">
                <span className="label">{t('reco.evidence')}</span>
                <span className={`badge result-${link.result.toLowerCase()}`}>{t(`verif.result.${link.result}`)}</span>
              </div>
              <p>
                <strong>{ev ? t(`evidence.type.${ev.evidence_type}`) : evidenceLabel(link.evidence_id)}</strong>
                {ev?.description ? ` · ${ev.description}` : ''}
              </p>
              {link.decision_comment && (
                <p className="evidence-text">
                  {t('reco.yourComment')} {link.decision_comment}
                </p>
              )}
            </div>
            <div className="exp-section">
              <span className="label">{t('just.title')}</span>
              {related.length === 0 ? (
                <p className="hint">{t('reco.noJustification')}</p>
              ) : (
                <JustificationList items={related} studentLabel={studentLabel} draft={draft} onRecorded={() => setHistoryKey((k) => k + 1)} />
              )}
            </div>
            {draft && (
              <div className="exp-section">
                <DecisionForm key={`${link.evidence_id}-${link.result}`} verificationId={v.verification_id} link={link} onSaved={refresh} />
              </div>
            )}
          </article>
        )
      })}

      {general.length > 0 && (
        <div className="exp-section">
          <span className="label">{t('reco.generalJustifications')}</span>
          <JustificationList items={general} studentLabel={studentLabel} draft={draft} onRecorded={() => setHistoryKey((k) => k + 1)} />
        </div>
      )}

      {draft && (
        <details className="verif-details">
          <summary>{t('reco.addJustification')}</summary>
          <JustificationForm verification={v} evidenceLabel={evidenceLabel} onAdded={() => refresh(t('reco.justificationAdded'))} />
        </details>
      )}

      {draft && (
        <div className="exp-section complete-panel">
          <span className="label">{t('reco.complete.title')}</span>
          <p className={undecided === 0 ? 'ok-text' : 'hint'}>
            {undecided === 0 ? t('reco.complete.allDecided') : t('reco.complete.undecided', { n: undecided })}
          </p>
          <p className="hint">{t('reco.complete.rule')}</p>
          {!confirming ? (
            <button type="button" className="btn wide" disabled={busy || undecided > 0} onClick={() => setConfirming(true)}>
              {t('reco.complete.button')}
            </button>
          ) : (
            <>
              <p className="state simulated">{t('reco.complete.confirmText')}</p>
              <div className="actions">
                <button type="button" className="btn ghost" onClick={() => setConfirming(false)}>
                  {t('common.cancel')}
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={() => run(() => verificationsApi.complete(v.verification_id), 'complete', t('reco.complete.done'))}
                >
                  {t('reco.complete.confirm')}
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {actionError.text && (
        <div className="inline-error" role="alert">
          <p>{actionError.text}</p>
          {actionError.detail && (
            <small className="history-raw" lang="en">
              {actionError.detail}
            </small>
          )}
        </div>
      )}

      {v.status === 'COMPLETED' && (
        <LazyDetails summary={t('sig.title')} load={loadSignatures}>
          {(items) =>
            items.length === 0 ? (
              <p className="hint">{t('sig.empty')}</p>
            ) : (
              <ul className="evidence-list">
                {items.map((s) => (
                  <SignatureItem key={s.signature_id} signature={s} evidenceLabel={evidenceLabel} />
                ))}
              </ul>
            )
          }
        </LazyDetails>
      )}

      <LazyDetails summary={t('history.title')} load={loadHistory} refreshKey={historyKey}>
        {(items) => (
          <ol className="history">
            {items.map((h) => (
              <li key={h.history_id}>
                <strong>{t(`history.${h.event_type}`)}</strong>
                <small className="meta">
                  {' '}
                  · {h.actor_recommender_id ? t('verif.you') : h.actor_student_id ? studentLabel : t('verif.system')} ·{' '}
                  {formatDateTime(h.created_at, lang)}
                </small>
                {h.description && (
                  <small className="history-raw" lang="en">
                    {h.description}
                  </small>
                )}
              </li>
            ))}
          </ol>
        )}
      </LazyDetails>

      {draft && !cancelling && (
        <button type="button" className="btn ghost wide" onClick={() => setCancelling(true)}>
          {t('reco.cancel')}
        </button>
      )}
      {draft && cancelling && (
        <div className="form">
          <label className="field">
            <span>{t('verif.cancelReason')}</span>
            <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={5000} />
          </label>
          <p className="hint">{t('verif.cancelHint')}</p>
          <div className="actions">
            <button type="button" className="btn ghost" onClick={() => setCancelling(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn danger"
              disabled={busy || !reason.trim()}
              onClick={() => run(() => verificationsApi.cancel(v.verification_id, reason.trim()), 'cancel', t('reco.cancelled'))}
            >
              {t('verif.cancelConfirm')}
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export default function RecommenderSpace() {
  const { t } = useT()
  const [filter, setFilter] = useState('DRAFT')
  const [state, setState] = useState({ status: 'loading', items: [], error: '' })
  const [openId, setOpenId] = useState(null)

  const load = useCallback(async () => {
    setState((s) => ({ ...s, status: 'loading' }))
    try {
      setState({ status: 'ok', items: await verificationsApi.listAssigned(filter), error: '' })
    } catch (err) {
      setState({ status: 'error', items: [], error: errorText(err, t) })
    }
  }, [filter, t])

  useEffect(() => {
    if (openId === null) load()
  }, [load, openId])

  if (openId !== null) return <ReviewVerification verificationId={openId} onBack={() => setOpenId(null)} />

  return (
    <section className="card" aria-labelledby="reco-title">
      <h2 id="reco-title">{t('reco.title')}</h2>
      <p className="hint">{t('reco.intro')}</p>
      <div className="seg-row" role="group" aria-label={t('reco.filter.label')}>
        {FILTERS.map((f) => (
          <button
            key={f || 'all'}
            type="button"
            className={filter === f ? 'btn small on' : 'btn ghost small'}
            aria-pressed={filter === f}
            onClick={() => setFilter(f)}
          >
            {t(`reco.filter.${f || 'ALL'}`)}
          </button>
        ))}
      </div>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <ErrorBox message={state.error} onRetry={load} />}
      {state.status === 'ok' && state.items.length === 0 && <Empty message={t(`reco.empty.${filter || 'ALL'}`)} />}
      {state.status === 'ok' &&
        state.items.map((v) => <VerificationSummary key={v.verification_id} verification={v} onOpen={() => setOpenId(v.verification_id)} />)}
    </section>
  )
}
