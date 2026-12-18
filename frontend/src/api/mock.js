// Couche API simulée : même forme de réponses que le contrat (docs/API_CONTRAT.md).
// Données gardées dans le localStorage du navigateur. À désactiver avec VITE_USE_MOCK=false.
import { mockScore } from './score.js'

const KEY = 'duoskills_mock_v1'

const REFERENTIEL = {
  teaching: { fr: 'Transmettre et expliquer', en: 'Teach and explain' },
  teamwork: { fr: "Esprit d'équipe", en: 'Teamwork' },
  responsibility: { fr: 'Responsabilité', en: 'Responsibility' },
  adaptability: { fr: 'Adaptabilité', en: 'Adaptability' },
}

const QUESTIONS = {
  fr: [
    'Super. Depuis combien de temps fais-tu ça, et à quelle fréquence ?',
    'Avec qui le fais-tu ? Quelqu\'un d\'autre est-il au courant ?',
    'Quel résultat as-tu obtenu, même petit ?',
    'Merci, c\'est très clair. Tu peux voir tes compétences.',
  ],
  en: [
    'Great. How long have you been doing this, and how often?',
    'Who do you do it with? Does anyone else know about it?',
    'What result did you get, even a small one?',
    'Thanks, that is very clear. You can see your skills now.',
  ],
}

const delay = (ms = 500) => new Promise((r) => setTimeout(r, ms))

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || { sessions: {}, validations: {} }
  } catch {
    return { sessions: {}, validations: {} }
  }
}
function save(db) {
  localStorage.setItem(KEY, JSON.stringify(db))
}
function session(db, id) {
  if (!db.sessions[id]) db.sessions[id] = { stories: [], competences: [] }
  return db.sessions[id]
}
function uid() {
  return crypto.randomUUID()
}
function pickRef(text) {
  const s = text.toLowerCase()
  if (/foot|sport|match|équipe|equipe|team|club/.test(s)) return 'teamwork'
  if (/aide|aid|frère|frere|brother|sister|maths|expliqu|teach|explain|cours/.test(s)) return 'teaching'
  if (/bénévol|benevol|volunt|association|responsab/.test(s)) return 'responsibility'
  return 'adaptability'
}
function withScore(c) {
  return { ...c, score: mockScore(c) }
}

export const mockApi = {
  async chat({ sessionId, message, lang }) {
    await delay(700)
    const db = load()
    const s = session(db, sessionId)
    s.stories.push(message)
    save(db)
    const list = QUESTIONS[lang] || QUESTIONS.fr
    return { reply: list[Math.min(s.stories.length - 1, list.length - 1)] }
  },

  async extract({ sessionId }) {
    await delay(900)
    const db = load()
    const s = session(db, sessionId)
    const text = s.stories.join(' ')
    const ref = pickRef(text)
    if (text && !s.competences.some((c) => c.ref_id === ref)) {
      s.competences.push({
        id: uid(),
        ref_id: ref,
        name: REFERENTIEL[ref],
        level: 2,
        justification: {
          fr: 'Tu en parles avec des exemples concrets et une pratique régulière.',
          en: 'You describe it with concrete examples and regular practice.',
        },
        evidence_quote: s.stories[0] || '',
        proofs: [],
        validations: [],
      })
      save(db)
    }
    return { competences: s.competences.map(withScore) }
  },

  async getProfile({ sessionId }) {
    await delay(300)
    const db = load()
    return { competences: session(db, sessionId).competences.map(withScore) }
  },

  async addProof({ sessionId, competenceId, type, value }) {
    await delay(300)
    const db = load()
    const c = session(db, sessionId).competences.find((x) => x.id === competenceId)
    if (!c) throw new Error('Competence not found')
    c.proofs.push({ id: uid(), type, value })
    save(db)
    return { competence: withScore(c) }
  },

  async requestValidation({ sessionId, competenceId, role }) {
    await delay(300)
    const db = load()
    const c = session(db, sessionId).competences.find((x) => x.id === competenceId)
    if (!c) throw new Error('Competence not found')
    const token = uid()
    c.validations.push({ id: token, role, status: 'pending', comment: '' })
    db.validations[token] = { sessionId, competenceId, role }
    save(db)
    return { token, url: `${window.location.origin}/v/${token}` }
  },

  async getValidation({ token }) {
    await delay(300)
    const db = load()
    const link = db.validations[token]
    if (!link) throw Object.assign(new Error('not_found'), { status: 404 })
    const c = session(db, link.sessionId).competences.find((x) => x.id === link.competenceId)
    const v = c.validations.find((x) => x.id === token)
    return {
      competence: { name: c.name, evidence_quote: c.evidence_quote, justification: c.justification },
      role: v.role,
      status: v.status,
    }
  },

  async submitValidation({ token, decision, comment }) {
    await delay(400)
    const db = load()
    const link = db.validations[token]
    if (!link) throw Object.assign(new Error('not_found'), { status: 404 })
    const c = session(db, link.sessionId).competences.find((x) => x.id === link.competenceId)
    const v = c.validations.find((x) => x.id === token)
    if (v.status !== 'pending') throw Object.assign(new Error('already_done'), { status: 409 })
    v.status = decision === 'confirm' ? 'confirmed' : 'refused'
    v.comment = comment || ''
    save(db)
    return { status: v.status }
  },

  async generateCv({ sessionId, lang }) {
    await delay(800)
    const db = load()
    const validated = session(db, sessionId).competences.filter((c) =>
      c.validations.some((v) => v.status === 'confirmed')
    )
    const lines = validated.map((c) =>
      lang === 'en'
        ? `${c.name.en}: put into practice regularly, confirmed by a third party.`
        : `${c.name.fr} : pratiqué régulièrement, confirmé par un tiers.`
    )
    return { text: lines.join('\n') }
  },
}
