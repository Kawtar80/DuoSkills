import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// Contrôle de la configuration avant de lancer ou de compiler le frontend.
// Toute variable VITE_* est copiée en clair dans le code envoyé au navigateur :
// elle ne doit jamais contenir de secret (les secrets restent dans backend/.env).
const SECRET_LIKE = /SECRET|PASSWORD|PASSWD|PRIVATE|TOKEN|JWT|SIGNATURE|CREDENTIAL|_KEY$/i
const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]'])

function checkEnv(env, command) {
  const problems = []
  for (const name of Object.keys(env)) {
    if (SECRET_LIKE.test(name)) problems.push(`${name} : une variable VITE_* est publique, n'y mettez jamais de secret.`)
  }

  const mode = env.VITE_USE_MOCK
  if (mode !== undefined && mode !== 'true' && mode !== 'false') {
    problems.push(`VITE_USE_MOCK doit valoir "true" ou "false" (valeur actuelle : "${mode}").`)
  }

  // Mode réel : l'URL du backend A est indispensable. Sans elle, les appels partiraient vers
  // le domaine du frontend, qui renvoie index.html pour toute adresse (réécriture SPA).
  if (mode === 'false') {
    const raw = env.VITE_API_URL
    let url = null
    try {
      url = new URL(raw)
    } catch {
      problems.push('VITE_API_URL est obligatoire en mode réel (ex. https://api.exemple.fr).')
    }
    if (url) {
      if (url.protocol !== 'https:' && url.protocol !== 'http:') problems.push('VITE_API_URL doit commencer par https://.')
      // Une page servie en HTTPS ne peut pas appeler une API en HTTP (contenu mixte bloqué) ;
      // le jeton de connexion circulerait aussi en clair. HTTP n'est accepté qu'en local.
      if (command === 'build' && url.protocol === 'http:' && !LOCAL_HOSTS.has(url.hostname)) {
        problems.push(`VITE_API_URL doit utiliser https:// pour une compilation de production (${raw}).`)
      }
      if (url.search || url.hash) problems.push('VITE_API_URL ne doit contenir ni « ? » ni « # ».')
    }
  }

  if (problems.length) {
    throw new Error(`Configuration du frontend invalide :\n- ${problems.join('\n- ')}\nVoir frontend/.env.example.`)
  }
}

export default defineConfig(({ command, mode }) => {
  // loadEnv lit les fichiers .env* et les variables VITE_* de l'environnement du processus.
  checkEnv(loadEnv(mode, process.cwd(), 'VITE_'), command)
  return {
    plugins: [react()],
  }
})
