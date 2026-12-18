import { useCallback, useEffect, useState } from 'react'
import {
  documentsApi,
  evidencesApi,
  experiencesApi,
  recommendersApi,
  signaturesApi,
  verificationsApi,
} from '../api/index.js'
import { useT } from '../i18n.jsx'
import { Loading, ErrorBox, Empty } from '../components/States.jsx'
import Sheet from '../components/Sheet.jsx'
import { EvidenceStatus } from './MyExperiences.jsx'

// Étape « Prouver » en mode réel : demandes de vérification de l'élève (routes /verifications de A).
// Le circuit est celui de A : l'élève choisit un recommandeur (par e-mail exact) et des preuves,
// puis ajoute des justifications. Un document n'est téléversé qu'au moment d'ajouter une
// justification, à laquelle il est aussitôt rattaché : c'est le seul rattachement prévu par A.

// Valeurs acceptées par A (schemas/common.py::JustificationType).
const JUSTIFICATION_TYPES = ['EXPLANATION', 'CORROBORATION', 'CONTEXT', 'OTHER']
// `document_type` est un texte libre côté A (1 à 50 caractères) ; ces valeurs reprennent ses exemples.
const DOCUMENT_TYPES = ['ATTESTATION', 'CERTIFICATE', 'PHOTO', 'OTHER']
// Extensions acceptées par A (services/documents.py::_ALLOWED_TYPES), qui vérifie aussi le contenu.
const ACCEPTED_FILES = '.pdf,.png,.jpg,.jpeg,.txt'

function errorText(err, t, context) {
  if (err?.status === 0) return t('auth.error.network')
  if (err?.status === 403) return t('verif.error.forbidden')
  if (err?.status === 413) return t('verif.error.tooLarge')
  if (err?.status === 400 && context === 'upload') return t('verif.error.fileType')
  if (err?.status === 404) {
    if (context === 'lookup') return t('verif.error.noRecommender')
    return t('exp.error.notFound')
  }
  if (err?.status === 409) {
    if (context === 'create') return t('verif.error.self')
    if (context === 'withdraw') return t('verif.error.withdraw')
    if (context === 'add') return t('verif.error.addConflict')
    return t('verif.error.closed')
  }
  if (err?.status === 400 || err?.status === 422) return t('auth.error.invalid')
  return t('common.error')
}

export function formatDateTime(iso, lang) {
  return new Date(iso).toLocaleString(lang === 'en' ? 'en-GB' : 'fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}

// Bloc repliable dont le contenu n'est chargé qu'à l'ouverture (et rechargé si `refreshKey` change).
export function LazyDetails({ summary, load, refreshKey, children }) {
  const [open, setOpen] = useState(false)
  const [state, setState] = useState({ status: 'idle', data: null, error: '' })
  const { t } = useT()

  const run = useCallback(async () => {
    setState((s) => ({ ...s, status: s.data ? 'ok' : 'loading' }))
    try {
      setState({ status: 'ok', data: await load(), error: '' })
    } catch (err) {
      setState({ status: 'error', data: null, error: errorText(err, t) })
    }
  }, [load, t])

  useEffect(() => {
    if (open) run()
  }, [open, refreshKey, run])

  return (
    <details className="verif-details" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{summary}</summary>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <ErrorBox message={state.error} onRetry={run} />}
      {state.status === 'ok' && children(state.data, run)}
    </details>
  )
}

function RecommenderPicker({ value, onChange }) {
  const { t } = useT()
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function search() {
    setBusy(true)
    setError('')
    onChange(null)
    try {
      onChange(await recommendersApi.lookup(email.trim()))
    } catch (err) {
      setError(errorText(err, t, 'lookup'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="field">
      <span>{t('verif.form.email')}</span>
      <div className="link-row">
        <input
          type="email"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value)
            onChange(null)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              if (email.trim()) search()
            }
          }}
          placeholder="prenom.nom@exemple.fr"
          autoComplete="off"
        />
        <button type="button" className="btn ghost" onClick={search} disabled={busy || !email.trim()}>
          {t('verif.form.find')}
        </button>
      </div>
      {error && (
        <small className="inline-error" role="alert">
          {error}
        </small>
      )}
      {value && (
        <p className="state ok found" role="status">
          {t('verif.form.found', { name: value.name })}
        </p>
      )}
      <small className="hint">{t('verif.identity')}</small>
    </div>
  )
}

function EvidenceLabel({ evidence, experienceTitle }) {
  const { t } = useT()
  return (
    <span className="evidence-label">
      <strong>{t(`evidence.type.${evidence.evidence_type}`)}</strong>
      {evidence.description ? ` · ${evidence.description}` : ''}
      <small className="meta"> — {experienceTitle(evidence.experience_id)}</small>
    </span>
  )
}

function NewVerificationForm({ evidences, experienceTitle, onClose, onCreated }) {
  const { t } = useT()
  const [recommender, setRecommender] = useState(null)
  const [selected, setSelected] = useState(() => new Set())
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const toggle = (id) =>
    setSelected((s) => {
      const next = new Set(s)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })

  async function submit(e) {
    e.preventDefault()
    if (!recommender || selected.size === 0) return
    setBusy(true)
    setError('')
    try {
      await verificationsApi.create({ recommenderId: recommender.recommender_id, evidenceIds: [...selected] })
      onCreated()
    } catch (err) {
      setError(errorText(err, t, 'create'))
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <RecommenderPicker value={recommender} onChange={setRecommender} />
      {evidences.length === 0 ? (
        <p className="hint">{t('verif.form.noEvidence')}</p>
      ) : (
        <fieldset className="choices">
          <legend>{t('verif.form.evidence')}</legend>
          {evidences.map((ev) => (
            <label key={ev.evidence_id} className={selected.has(ev.evidence_id) ? 'choice on' : 'choice'}>
              <input type="checkbox" checked={selected.has(ev.evidence_id)} onChange={() => toggle(ev.evidence_id)} />
              <EvidenceLabel evidence={ev} experienceTitle={experienceTitle} />
              <EvidenceStatus status={ev.verification_status} />
            </label>
          ))}
        </fieldset>
      )}
      <p className="hint">{t('verif.form.lockWarning')}</p>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn ghost" onClick={onClose}>
          {t('common.cancel')}
        </button>
        <button type="submit" className="btn" disabled={busy || !recommender || selected.size === 0}>
          {t('verif.form.submit')}
        </button>
      </div>
    </form>
  )
}

// `actions` (facultatif) : contrôles supplémentaires, utilisés par l'espace recommandeur.
export function DocumentItem({ documentId, actions }) {
  const { t } = useT()
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    documentsApi
      .get(documentId)
      .then((d) => alive && setDoc(d))
      .catch((err) => alive && setError(errorText(err, t)))
    return () => {
      alive = false
    }
  }, [documentId, t])

  async function download() {
    setError('')
    try {
      const blob = await documentsApi.download(documentId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = doc.file_name
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (err) {
      setError(errorText(err, t))
    }
  }

  if (error) return <li className="inline-error">{error}</li>
  if (!doc) return <li className="hint">{t('common.loading')}</li>
  return (
    <li className="document">
      <span className="document-name">📎 {doc.file_name}</span>
      <span className="badge-row">
        <span className={`badge doc-${doc.integrity_status.toLowerCase()}`}>
          {t('doc.integrity')} : {t(`doc.integrity.${doc.integrity_status}`)}
        </span>
        <span className={`badge doc-${doc.authenticity_status.toLowerCase()}`}>
          {t('doc.authenticity')} : {t(`doc.authenticity.${doc.authenticity_status}`)}
        </span>
      </span>
      <button type="button" className="btn ghost" onClick={download}>
        {t('doc.download')}
      </button>
      {actions?.(doc, setDoc)}
    </li>
  )
}

export function JustificationForm({ verification, evidenceLabel, onAdded }) {
  const { t } = useT()
  const [description, setDescription] = useState('')
  const [type, setType] = useState('CORROBORATION')
  const [evidenceIds, setEvidenceIds] = useState(() => new Set(verification.evidences.map((e) => e.evidence_id)))
  const [file, setFile] = useState(null)
  const [documentType, setDocumentType] = useState('ATTESTATION')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fileKey, setFileKey] = useState(0)

  const toggle = (id) =>
    setEvidenceIds((s) => {
      const next = new Set(s)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })

  async function submit(e) {
    e.preventDefault()
    if (!description.trim()) return
    setBusy(true)
    setError('')
    let uploaded = null
    try {
      if (file) {
        try {
          uploaded = await documentsApi.upload(file, documentType)
        } catch (err) {
          setError(errorText(err, t, 'upload'))
          return
        }
      }
      await verificationsApi.addJustification(verification.verification_id, {
        description: description.trim(),
        justificationType: type,
        evidenceIds: [...evidenceIds],
        documentIds: uploaded ? [uploaded.document_id] : [],
      })
      setDescription('')
      setFile(null)
      setFileKey((k) => k + 1)
      onAdded()
    } catch (err) {
      // Le document n'a pas pu être rattaché : on le supprime pour ne pas laisser de fichier orphelin
      // (A l'autorise tant qu'aucune justification ne l'utilise).
      if (uploaded) await documentsApi.remove(uploaded.document_id).catch(() => {})
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form justification-form" onSubmit={submit}>
      <h4>{t('just.form.title')}</h4>
      <label className="field">
        <span>{t('just.form.description')}</span>
        <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000} required />
      </label>
      <fieldset className="choices compact">
        <legend>{t('just.form.type')}</legend>
        {JUSTIFICATION_TYPES.map((value) => (
          <label key={value} className={type === value ? 'choice on' : 'choice'}>
            <input type="radio" name={`just-type-${verification.verification_id}`} checked={type === value} onChange={() => setType(value)} />
            {t(`just.type.${value}`)}
          </label>
        ))}
      </fieldset>
      <fieldset className="choices compact">
        <legend>{t('just.form.evidence')}</legend>
        {verification.evidences.map((link) => (
          <label key={link.evidence_id} className={evidenceIds.has(link.evidence_id) ? 'choice on' : 'choice'}>
            <input type="checkbox" checked={evidenceIds.has(link.evidence_id)} onChange={() => toggle(link.evidence_id)} />
            {evidenceLabel(link.evidence_id)}
          </label>
        ))}
      </fieldset>
      <label className="field">
        <span>{t('just.form.file')}</span>
        <input key={fileKey} type="file" accept={ACCEPTED_FILES} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <small className="hint">{t('just.form.fileHint')}</small>
      </label>
      {file && (
        <label className="field">
          <span>{t('just.form.documentType')}</span>
          <select value={documentType} onChange={(e) => setDocumentType(e.target.value)}>
            {DOCUMENT_TYPES.map((value) => (
              <option key={value} value={value}>
                {t(`doc.type.${value}`)}
              </option>
            ))}
          </select>
        </label>
      )}
      <p className="hint">{t('just.form.rule')}</p>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="btn" disabled={busy || !description.trim()}>
        {busy ? t('common.loading') : t('just.form.submit')}
      </button>
    </form>
  )
}

export function SignatureItem({ signature, evidenceLabel }) {
  const { t, lang } = useT()
  const [check, setCheck] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function verify() {
    setBusy(true)
    setError('')
    try {
      setCheck(await signaturesApi.verify(signature.signature_id))
    } catch (err) {
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="signature">
      <span>
        ✍️ {evidenceLabel(signature.evidence_id)}
      </span>
      <small className="meta">
        {t('sig.by', { name: signature.signer.name, date: formatDateTime(signature.signed_at, lang) })} · {signature.algorithm}
      </small>
      <button type="button" className="btn ghost" onClick={verify} disabled={busy}>
        {t('sig.verify')}
      </button>
      {check && (
        <p className={check.valid ? 'state ok sig-result' : 'inline-error sig-result'} role="status">
          {check.valid ? t('sig.valid') : t('sig.invalid')}
          {!check.valid && (
            <small className="meta">
              {' '}
              {t('sig.parts', {
                content: check.content_hash_matches ? '✓' : '✗',
                signature: check.signature_matches ? '✓' : '✗',
                files: check.files_intact ? '✓' : '✗',
              })}
            </small>
          )}
        </p>
      )}
      {check && <small className="hint">{t('trust.disclaimer')}</small>}
      {error && <small className="inline-error">{error}</small>}
    </li>
  )
}

function VerificationCard({ verification: v, evidenceById, experienceTitle, myEvidences, onChanged }) {
  const { t, lang } = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [toAdd, setToAdd] = useState('')
  const [cancelling, setCancelling] = useState(false)
  const [reason, setReason] = useState('')
  const [justRefresh, setJustRefresh] = useState(0)

  const draft = v.status === 'DRAFT'
  const inThis = new Set(v.evidences.map((e) => e.evidence_id))
  const addable = myEvidences.filter((e) => !inThis.has(e.evidence_id))
  const evidenceLabel = (id) => {
    const ev = evidenceById[id]
    if (!ev) return t('verif.evidenceN', { id })
    return `${t(`evidence.type.${ev.evidence_type}`)}${ev.description ? ` · ${ev.description}` : ''}`
  }
  const actor = (h) =>
    h.actor_recommender_id ? v.recommender.name : h.actor_student_id ? t('verif.you') : t('verif.system')

  async function run(action, context) {
    setBusy(true)
    setError('')
    try {
      await action()
      setToAdd('')
      setCancelling(false)
      setReason('')
      onChanged()
    } catch (err) {
      setError(errorText(err, t, context))
    } finally {
      setBusy(false)
    }
  }

  const loadJustifications = useCallback(() => verificationsApi.justifications(v.verification_id), [v.verification_id])
  const loadHistory = useCallback(() => verificationsApi.history(v.verification_id), [v.verification_id])
  const loadSignatures = useCallback(() => verificationsApi.signatures(v.verification_id), [v.verification_id])

  return (
    <article className="skill-card verif-card" aria-label={t('verif.with', { name: v.recommender.name })}>
      <div className="evidence-head">
        <h3>{t('verif.with', { name: v.recommender.name })}</h3>
        <span className={`badge verif-${v.status.toLowerCase()}`}>{t(`verif.status.${v.status}`)}</span>
      </div>
      <p className="meta">
        {v.recommender.email} · {t('verif.created', { date: formatDateTime(v.created_at, lang) })}
        {v.completed_at && ` · ${t('verif.completed', { date: formatDateTime(v.completed_at, lang) })}`}
      </p>
      {!v.recommender.identity_verified && <p className="hint">{t('verif.identity')}</p>}

      <ul className="evidence-list">
        {v.evidences.map((link) => {
          const ev = evidenceById[link.evidence_id]
          return (
            <li key={link.evidence_id} className="evidence">
              <div className="evidence-head">
                {ev ? <EvidenceLabel evidence={ev} experienceTitle={experienceTitle} /> : <span>{evidenceLabel(link.evidence_id)}</span>}
                <span className={`badge result-${link.result.toLowerCase()}`}>{t(`verif.result.${link.result}`)}</span>
              </div>
              {link.decision_comment && (
                <p className="evidence-text">
                  {t('verif.comment')} {link.decision_comment}
                </p>
              )}
              {draft && (link.result === 'PENDING' || link.result === 'NEEDS_INFO') && v.evidences.length > 1 && (
                <button
                  type="button"
                  className="btn ghost small"
                  disabled={busy}
                  onClick={() => run(() => verificationsApi.withdrawEvidence(v.verification_id, link.evidence_id), 'withdraw')}
                >
                  {t('verif.withdraw')}
                </button>
              )}
            </li>
          )
        })}
      </ul>

      {draft && addable.length > 0 && (
        <div className="link-row">
          <select value={toAdd} onChange={(e) => setToAdd(e.target.value)} aria-label={t('verif.addEvidence')}>
            <option value="">{t('verif.addEvidence')}</option>
            {addable.map((ev) => (
              <option key={ev.evidence_id} value={ev.evidence_id}>
                {evidenceLabel(ev.evidence_id)}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn ghost"
            disabled={busy || !toAdd}
            onClick={() => run(() => verificationsApi.addEvidence(v.verification_id, Number(toAdd)), 'add')}
          >
            {t('verif.add')}
          </button>
        </div>
      )}

      <LazyDetails summary={t('just.title')} load={loadJustifications} refreshKey={justRefresh}>
        {(items) => (
          <>
            <p className="hint">{t('doc.trustNote')}</p>
            {items.length === 0 ? (
              <p className="hint">{t('just.empty')}</p>
            ) : (
              <ul className="evidence-list">
                {items.map((j) => (
                  <li key={j.justification_id} className="evidence">
                    <div className="evidence-head">
                      <strong>{t(`just.type.${j.justification_type}`)}</strong>
                      <small className="meta">
                        {j.creator_recommender_id ? v.recommender.name : t('verif.you')} · {formatDateTime(j.created_at, lang)}
                      </small>
                    </div>
                    <p className="evidence-text">{j.description}</p>
                    {j.evidence_ids.length > 0 && (
                      <small className="meta">
                        {t('just.about')} {j.evidence_ids.map(evidenceLabel).join(' ; ')}
                      </small>
                    )}
                    {j.document_ids.length > 0 && (
                      <ul className="document-list">
                        {j.document_ids.map((id) => (
                          <DocumentItem key={id} documentId={id} />
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {draft && (
              <JustificationForm
                verification={v}
                evidenceLabel={evidenceLabel}
                onAdded={() => setJustRefresh((k) => k + 1)}
              />
            )}
          </>
        )}
      </LazyDetails>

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

      <LazyDetails summary={t('history.title')} load={loadHistory} refreshKey={`${justRefresh}-${v.status}-${v.evidences.length}`}>
        {(items) => (
          <ol className="history">
            {items.map((h) => (
              <li key={h.history_id}>
                <strong>{t(`history.${h.event_type}`)}</strong>
                <small className="meta">
                  {' '}
                  · {actor(h)} · {formatDateTime(h.created_at, lang)}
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
          {t('verif.cancel')}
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
              onClick={() => run(() => verificationsApi.cancel(v.verification_id, reason.trim()), 'cancel')}
            >
              {t('verif.cancelConfirm')}
            </button>
          </div>
        </div>
      )}

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
    </article>
  )
}

export default function MyVerifications({ active, version, onChanged }) {
  const { t } = useT()
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [data, setData] = useState({ verifications: [], evidences: [], titles: {} })
  const [creating, setCreating] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setStatus((s) => (s === 'ok' ? s : 'loading'))
    try {
      const [verifications, evidences, experiences] = await Promise.all([
        verificationsApi.listMine(),
        evidencesApi.listMine(),
        experiencesApi.listMine(),
      ])
      const titles = Object.fromEntries(experiences.map((x) => [x.experience_id, x.title]))
      setData({ verifications, evidences, titles })
      setStatus('ok')
    } catch (err) {
      setError(errorText(err, t))
      setStatus('error')
    }
  }, [t])

  useEffect(() => {
    if (active) load()
  }, [active, version, load])

  const changed = useCallback(
    (message) => {
      if (message) setNotice(message)
      // Soumettre ou retirer une preuve change son statut et le score : le parent recharge tout.
      if (onChanged) onChanged()
      else load()
    },
    [load, onChanged]
  )
  const close = useCallback(() => setCreating(false), [])
  const evidenceById = Object.fromEntries(data.evidences.map((e) => [e.evidence_id, e]))
  const experienceTitle = (id) => data.titles[id] ?? t('verif.experienceN', { id })

  return (
    <section className="card" aria-labelledby="my-verif-title">
      <h2 id="my-verif-title">{t('verif.title')}</h2>
      <p className="hint">{t('verif.intro')}</p>

      {notice && (
        <p className="state ok" role="status">
          {notice}
        </p>
      )}
      {status === 'loading' && <Loading />}
      {status === 'error' && <ErrorBox message={error} onRetry={load} />}
      {status === 'ok' && data.verifications.length === 0 && (
        <Empty message={t('verif.empty')} actionLabel={t('verif.new')} onAction={() => setCreating(true)} />
      )}
      {status === 'ok' && data.verifications.length > 0 && (
        <>
          {data.verifications.map((v) => (
            <VerificationCard
              key={v.verification_id}
              verification={v}
              evidenceById={evidenceById}
              experienceTitle={experienceTitle}
              myEvidences={data.evidences}
              onChanged={() => changed('')}
            />
          ))}
          <button type="button" className="btn wide" onClick={() => setCreating(true)}>
            {t('verif.new')}
          </button>
        </>
      )}

      {creating && (
        <Sheet title={t('verif.form.title')} onClose={close}>
          <NewVerificationForm
            evidences={data.evidences}
            experienceTitle={experienceTitle}
            onClose={close}
            onCreated={() => {
              close()
              changed(t('verif.created.notice'))
            }}
          />
        </Sheet>
      )}
    </section>
  )
}
