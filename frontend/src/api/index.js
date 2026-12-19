import { mockApi } from './mock.js'
import { authApi, skillsApi, experiencesApi, evidencesApi, recommendersApi, verificationsApi, documentsApi, signaturesApi } from './http.js'

// Par défaut : API simulée, sans backend ni compte (démo autonome).
// VITE_USE_MOCK=false dans .env : connexion obligatoire auprès du backend A (VITE_API_URL).
export const useMock = import.meta.env.VITE_USE_MOCK !== 'false'

// API simulée du prototype de B. En mode mock, elle sert toute l'application.
// En mode réel, seuls le chat, l'extraction et le CV (travail de C) l'utilisent encore,
// et l'interface les signale comme simulés : le contrat du prototype (prototypeHttp.js)
// n'existe pas dans A.
const api = mockApi
export default api

// Routes réelles du backend A (mode réel uniquement).
export { authApi, skillsApi, experiencesApi, evidencesApi, recommendersApi, verificationsApi, documentsApi, signaturesApi }

export function getSessionId() {
  try {
    let id = localStorage.getItem('duoskills_session')
    if (!id) {
      id = crypto.randomUUID()
      localStorage.setItem('duoskills_session', id)
    }
    return id
  } catch {
    return 'session-sans-stockage'
  }
}
