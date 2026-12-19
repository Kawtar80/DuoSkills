// Appels réels vers le backend A (FastAPI). Le contrat de référence est l'OpenAPI de A (/docs).
import { clearSession, getToken } from './session.js'

const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
const TIMEOUT_MS = 30000

/**
 * Erreur d'appel API.
 * - status : code HTTP (0 = réseau indisponible ou délai dépassé)
 * - message : texte lisible (le `detail` de A quand il existe)
 * - fieldErrors : pour une 422, { nomDuChamp: message } construit depuis le `detail` de FastAPI
 */
export class ApiError extends Error {
  constructor(status, message, { detail = null, fieldErrors = {} } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.fieldErrors = fieldErrors
  }
}

function toApiError(status, data) {
  const detail = data?.detail ?? null
  if (typeof detail === 'string') return new ApiError(status, detail, { detail })
  // 422 de FastAPI : detail = [{ loc: ['body', 'password'], msg: '...' }, ...]
  if (Array.isArray(detail)) {
    const fieldErrors = {}
    for (const item of detail) {
      const field = Array.isArray(item?.loc) ? item.loc[item.loc.length - 1] : null
      if (field && !(field in fieldErrors)) fieldErrors[field] = item.msg
    }
    return new ApiError(status, detail[0]?.msg || `HTTP ${status}`, { detail, fieldErrors })
  }
  return new ApiError(status, `HTTP ${status}`, { detail })
}

function buildUrl(path, query) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query || {})) {
    if (value !== undefined && value !== null && value !== '') params.append(key, value)
  }
  const qs = params.toString()
  return `${BASE}${path}${qs ? `?${qs}` : ''}`
}

/**
 * Requête vers A.
 * @param {string} path         chemin commençant par « / »
 * @param {object} options
 * @param {string} [options.method]
 * @param {object} [options.query]        paramètres d'URL
 * @param {object} [options.body]         corps JSON
 * @param {FormData} [options.form]       corps multipart (uploads) : le navigateur fixe le Content-Type
 * @param {boolean} [options.auth=true]   ajoute « Authorization: Bearer <token> »
 * @param {'json'|'blob'} [options.responseType='json']
 */
export async function apiRequest(
  path,
  { method = 'GET', query, body, form, auth = true, responseType = 'json' } = {}
) {
  const headers = {}
  let payload
  if (form) {
    payload = form
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const token = auth ? getToken() : null
  if (token) headers.Authorization = `Bearer ${token}`

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  let res
  try {
    res = await fetch(buildUrl(path, query), { method, headers, body: payload, signal: controller.signal })
  } catch (err) {
    const timedOut = err?.name === 'AbortError'
    throw new ApiError(0, timedOut ? 'timeout' : 'network')
  } finally {
    clearTimeout(timer)
  }

  if (!res.ok) {
    let data = null
    try {
      data = await res.json()
    } catch {
      /* corps vide ou non JSON */
    }
    // Token refusé (expiré, invalide, compte désactivé) : la session locale n'est plus valable.
    if (res.status === 401 && token) clearSession('unauthorized')
    throw toApiError(res.status, data)
  }

  if (responseType === 'blob') return res.blob()
  if (res.status === 204) return null
  const text = await res.text()
  return text ? JSON.parse(text) : null
}

// --- Authentification et compte (routes de A) ----------------------------------------

export const authApi = {
  /** POST /auth/register/{student|recommender} → AccountOut */
  register: ({ role, name, email, password }) =>
    apiRequest(`/auth/register/${role === 'recommender' ? 'recommender' : 'student'}`, {
      method: 'POST',
      body: { name, email, password },
      auth: false,
    }),
  /** POST /auth/login → { access_token, token_type, expires_in, role } */
  login: ({ email, password, role }) =>
    apiRequest('/auth/login', { method: 'POST', body: { email, password, role }, auth: false }),
  /** GET /accounts/me → AccountOut { id, role, name, email, status } */
  me: () => apiRequest('/accounts/me'),
}

// --- Compétences (routes de A) --------------------------------------------------------

export const skillsApi = {
  /** GET /skills → { items: SkillOut[], total, limit, offset } (catalogue partagé) */
  searchCatalog: ({ search, limit = 20, offset = 0 } = {}) =>
    apiRequest('/skills', { query: { search, limit, offset } }),
  /** POST /skills → SkillOut ; 409 si le nom existe déjà (sans tenir compte de la casse) */
  createCatalogSkill: ({ name, category }) =>
    apiRequest('/skills', { method: 'POST', body: category ? { name, category } : { name } }),
  /** GET /skills/{id} → SkillOut */
  get: (skillId) => apiRequest(`/skills/${skillId}`),
  /** GET /students/me/skills → StudentSkillOut[] { skill, level, trust } */
  listMine: () => apiRequest('/students/me/skills'),
  /** POST /students/me/skills → StudentSkillOut ; 409 déjà présente, 404 compétence inconnue */
  addMine: ({ skillId, level }) =>
    apiRequest('/students/me/skills', { method: 'POST', body: { skill_id: skillId, level } }),
}

// --- Expériences et preuves (routes de A) ---------------------------------------------

// A limite chaque page à 100 éléments : on enchaîne les pages pour tout récupérer.
async function fetchAllPages(path, query = {}) {
  const items = []
  for (let offset = 0; ; offset += 100) {
    const page = await apiRequest(path, { query: { ...query, limit: 100, offset } })
    items.push(...page.items)
    if (page.items.length === 0 || items.length >= page.total) return items
  }
}

export const experiencesApi = {
  /** GET /experiences → toutes les ExperienceOut de l'élève (skill_ids inclus) */
  listMine: () => fetchAllPages('/experiences'),
  /** POST /experiences → ExperienceOut ; 422 si end_date < start_date */
  create: ({ title, description, startDate, endDate }) =>
    apiRequest('/experiences', {
      method: 'POST',
      body: {
        title,
        ...(description ? { description } : {}),
        ...(startDate ? { start_date: startDate } : {}),
        ...(endDate ? { end_date: endDate } : {}),
      },
    }),
  /** POST /experiences/{id}/skills → ExperienceOut ; 409 déjà liée ou expérience verrouillée */
  linkSkill: (experienceId, skillId) =>
    apiRequest(`/experiences/${experienceId}/skills`, { method: 'POST', body: { skill_id: skillId } }),
  /** DELETE /experiences/{id}/skills/{skillId} → 204 ; 409 si expérience verrouillée */
  unlinkSkill: (experienceId, skillId) =>
    apiRequest(`/experiences/${experienceId}/skills/${skillId}`, { method: 'DELETE' }),
  /** GET /experiences/{id} → ExperienceOut ; visible par un recommandeur chargé d'une preuve de l'expérience */
  get: (experienceId) => apiRequest(`/experiences/${experienceId}`),
}

export const evidencesApi = {
  /** GET /evidences → toutes les EvidenceOut de l'élève (verification_status, is_locked) */
  listMine: () => fetchAllPages('/evidences'),
  /** GET /evidences/{id} → EvidenceOut ; visible par un recommandeur chargé de la vérifier */
  get: (evidenceId) => apiRequest(`/evidences/${evidenceId}`),
  /** POST /evidences → EvidenceOut ; 404 si l'expérience n'est pas à l'élève */
  create: ({ experienceId, evidenceType, description }) =>
    apiRequest('/evidences', {
      method: 'POST',
      body: {
        experience_id: experienceId,
        evidence_type: evidenceType,
        ...(description ? { description } : {}),
      },
    }),
}

// --- Vérifications, justifications, documents et signatures (routes de A) ----------------

export const recommendersApi = {
  /** GET /recommenders/lookup?email= → { recommender_id, name } ; 404 si aucun recommandeur actif */
  lookup: (email) => apiRequest('/recommenders/lookup', { query: { email } }),
}

export const verificationsApi = {
  /** GET /verifications → toutes les VerificationOut concernant les preuves de l'élève */
  listMine: () => fetchAllPages('/verifications'),
  /** GET /verifications?status= → recommandeur : les vérifications qui lui sont confiées */
  listAssigned: (status) => fetchAllPages('/verifications', status ? { status } : {}),
  /** GET /verifications/{id} → VerificationOut */
  get: (verificationId) => apiRequest(`/verifications/${verificationId}`),
  /** POST /verifications/{id}/evidences/{evidenceId}/decision → VerificationOut (recommandeur assigné) ; commentaire obligatoire pour REJECTED */
  decide: (verificationId, evidenceId, { result, comment }) =>
    apiRequest(`/verifications/${verificationId}/evidences/${evidenceId}/decision`, {
      method: 'POST',
      body: comment ? { result, decision_comment: comment } : { result },
    }),
  /** POST /verifications/{id}/complete → VerificationOut (COMPLETED) ; 409 avec la liste des conditions manquantes */
  complete: (verificationId) => apiRequest(`/verifications/${verificationId}/complete`, { method: 'POST' }),
  /** POST /verifications → VerificationOut (DRAFT) ; 409 si l'élève se choisit lui-même */
  create: ({ recommenderId, evidenceIds }) =>
    apiRequest('/verifications', { method: 'POST', body: { recommender_id: recommenderId, evidence_ids: evidenceIds } }),
  /** POST /verifications/{id}/evidences → VerificationOut ; 409 si déjà présente ou demande close */
  addEvidence: (verificationId, evidenceId) =>
    apiRequest(`/verifications/${verificationId}/evidences`, { method: 'POST', body: { evidence_id: evidenceId } }),
  /** DELETE /verifications/{id}/evidences/{evidenceId} → VerificationOut ; 409 si décision, dernière preuve ou justifiée */
  withdrawEvidence: (verificationId, evidenceId) =>
    apiRequest(`/verifications/${verificationId}/evidences/${evidenceId}`, { method: 'DELETE' }),
  /** GET /verifications/{id}/justifications → JustificationOut[] */
  justifications: (verificationId) => apiRequest(`/verifications/${verificationId}/justifications`),
  /** POST /verifications/{id}/justifications → JustificationOut */
  addJustification: (verificationId, { description, justificationType, evidenceIds = [], documentIds = [] }) =>
    apiRequest(`/verifications/${verificationId}/justifications`, {
      method: 'POST',
      body: { description, justification_type: justificationType, evidence_ids: evidenceIds, document_ids: documentIds },
    }),
  /** POST /verifications/{id}/cancel → VerificationOut (CANCELLED) */
  cancel: (verificationId, reason) =>
    apiRequest(`/verifications/${verificationId}/cancel`, { method: 'POST', body: { reason } }),
  /** GET /verifications/{id}/history → HistoryOut[] (lecture seule) */
  history: (verificationId) => apiRequest(`/verifications/${verificationId}/history`),
  /** GET /verifications/{id}/signatures → SignatureOut[] */
  signatures: (verificationId) => apiRequest(`/verifications/${verificationId}/signatures`),
}

export const documentsApi = {
  /** POST /documents (multipart : file, document_type) → DocumentOut ; A calcule l'empreinte SHA-256 */
  upload: (file, documentType) => {
    const form = new FormData()
    form.append('file', file)
    form.append('document_type', documentType)
    return apiRequest('/documents', { method: 'POST', form })
  },
  /** GET /documents/{id} → DocumentOut (statuts d'intégrité et d'authenticité) */
  get: (documentId) => apiRequest(`/documents/${documentId}`),
  /** GET /documents/{id}/download → Blob */
  download: (documentId) => apiRequest(`/documents/${documentId}/download`, { responseType: 'blob' }),
  /** POST /documents/{id}/integrity-check → IntegrityCheckOut (empreinte SHA-256 recalculée par A) */
  checkIntegrity: (documentId) => apiRequest(`/documents/${documentId}/integrity-check`, { method: 'POST' }),
  /** PATCH /documents/{id}/authenticity → DocumentOut (recommandeur d'une vérification en cours utilisant le document) */
  setAuthenticity: (documentId, status) =>
    apiRequest(`/documents/${documentId}/authenticity`, { method: 'PATCH', body: { authenticity_status: status } }),
  /** DELETE /documents/{id} → 204 ; seulement par son auteur et tant qu'aucune justification ne l'utilise */
  remove: (documentId) => apiRequest(`/documents/${documentId}`, { method: 'DELETE' }),
}

export const signaturesApi = {
  /** GET /signatures/{id}/verify → SignatureCheckOut (recalcul du contenu signé et des fichiers) */
  verify: (signatureId) => apiRequest(`/signatures/${signatureId}/verify`),
}
