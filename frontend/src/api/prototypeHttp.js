// Client du contrat du prototype de B (docs/API_CONTRAT.md) : /profile, /proof,
// /validation-link, /validation/{token}, /chat, /extract, /generate-cv.
// Ces routes n'existent pas dans le backend A : ce client n'est donc PAS branché.
// Il est conservé comme référence pendant le portage de chaque fonctionnalité vers A
// (en attendant, ces fonctionnalités utilisent l'API simulée, voir index.js).
const BASE = import.meta.env.VITE_API_URL || ''
const TIMEOUT_MS = 30000

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    const res = await fetch(`${BASE}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
    let data = null
    try {
      data = await res.json()
    } catch {
      /* réponse vide */
    }
    if (!res.ok) {
      const detail = data && (data.detail || data.error)
      const err = new Error(typeof detail === 'string' ? detail : `HTTP ${res.status}`)
      err.status = res.status
      throw err
    }
    return data
  } finally {
    clearTimeout(timer)
  }
}

export const prototypeHttpApi = {
  chat: ({ sessionId, message, lang }) =>
    request('/chat', { method: 'POST', body: { session_id: sessionId, message, lang } }),
  extract: ({ sessionId, lang }) =>
    request('/extract', { method: 'POST', body: { session_id: sessionId, lang } }),
  getProfile: ({ sessionId }) => request(`/profile?session_id=${encodeURIComponent(sessionId)}`),
  addProof: ({ sessionId, competenceId, type, value }) =>
    request('/proof', {
      method: 'POST',
      body: { session_id: sessionId, competence_id: competenceId, type, value },
    }),
  requestValidation: ({ sessionId, competenceId, role }) =>
    request('/validation-link', {
      method: 'POST',
      body: { session_id: sessionId, competence_id: competenceId, role },
    }),
  getValidation: ({ token }) => request(`/validation/${encodeURIComponent(token)}`),
  submitValidation: ({ token, decision, comment }) =>
    request(`/validation/${encodeURIComponent(token)}`, {
      method: 'POST',
      body: { decision, comment },
    }),
  generateCv: ({ sessionId, lang }) =>
    request('/generate-cv', { method: 'POST', body: { session_id: sessionId, lang } }),
}
