import { mockApi } from './mock.js'
import { httpApi } from './http.js'

// Par défaut : API simulée. Mettre VITE_USE_MOCK=false dans .env pour utiliser le vrai backend.
const useMock = import.meta.env.VITE_USE_MOCK !== 'false'

const api = useMock ? mockApi : httpApi
export default api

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
