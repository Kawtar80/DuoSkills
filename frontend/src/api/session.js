// Session JWT du backend A.
//
// - Stockage dans sessionStorage : la session disparaît à la fermeture de l'onglet
//   et n'est pas partagée entre onglets (moins exposée que localStorage).
// - L'expiration vient de `expires_in` renvoyé par POST /auth/login : le frontend ne
//   décode pas le JWT, c'est le backend qui reste la référence. Une petite marge
//   évite d'envoyer un token qui expirerait pendant la requête.
// - Le backend n'a pas de route de déconnexion : se déconnecter efface la session
//   locale ; le token reste techniquement valide côté serveur jusqu'à son expiration.

const KEY = 'duoskills_auth_v1'
const EXPIRY_MARGIN_MS = 30_000

const listeners = new Set()
let expiryTimer = null

function read() {
  try {
    const raw = sessionStorage.getItem(KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function notify(reason) {
  for (const listener of listeners) listener(reason)
}

function scheduleExpiry(session) {
  clearTimeout(expiryTimer)
  if (!session) return
  const delay = session.expiresAt - Date.now()
  // setTimeout ne gère pas les délais supérieurs à ~24,8 jours
  if (delay < 2 ** 31 - 1) expiryTimer = setTimeout(() => clearSession('expired'), Math.max(delay, 0))
}

/** Session courante si elle n'a pas expiré, sinon null (et la session est effacée). */
export function getSession() {
  const session = read()
  if (!session) return null
  if (Date.now() >= session.expiresAt) {
    clearSession('expired')
    return null
  }
  return session
}

export function getToken() {
  return getSession()?.token ?? null
}

/** Enregistre la réponse de POST /auth/login. */
export function saveSession({ access_token, expires_in, role }) {
  const session = {
    token: access_token,
    role,
    expiresAt: Date.now() + expires_in * 1000 - EXPIRY_MARGIN_MS,
  }
  try {
    sessionStorage.setItem(KEY, JSON.stringify(session))
  } catch {
    /* stockage indisponible : la session ne survivra pas à un rechargement */
  }
  scheduleExpiry(session)
  notify('login')
  return session
}

/** Efface la session. `reason` : 'logout' | 'expired' | 'unauthorized'. */
export function clearSession(reason = 'logout') {
  clearTimeout(expiryTimer)
  const hadSession = read() !== null
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    /* rien à effacer */
  }
  if (hadSession) notify(reason)
}

/** Abonnement aux changements de session ; renvoie la fonction de désabonnement. */
export function onSessionChange(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

// Au chargement de la page, reprogrammer l'expiration d'une session existante.
scheduleExpiry(getSession())
