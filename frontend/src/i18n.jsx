import { createContext, useContext, useState, useEffect, useCallback } from 'react'

// Textes PROVISOIRES : C fournira les textes finaux (tâche « Textes de l'interface »).
const dict = {
  fr: {
    'app.name': 'DuoSkills',
    'app.tagline': 'Ce que tu sais faire a de la valeur. Prouve-le.',
    'lang.label': 'Langue',
    'step.tell': 'Raconter',
    'step.prove': 'Prouver',
    'step.value': 'Valoriser',
    'step.nav': 'Étapes',
    'nav.prev': 'Précédent',
    'nav.next': 'Suivant',
    'common.retry': 'Réessayer',
    'common.cancel': 'Annuler',
    'common.copy': 'Copier',
    'common.copied': 'Copié',
    'common.loading': 'Chargement…',
    'common.error': 'Un problème est survenu. Vérifie ta connexion et réessaie.',

    'chat.title': 'Raconte une expérience',
    'chat.greeting':
      'Bonjour ! Raconte-moi quelque chose que tu as fait et dont tu es fier : sport, bénévolat, aide à la maison, projet perso…',
    'chat.placeholder': 'Écris ton message…',
    'chat.send': 'Envoyer',
    'chat.typing': "L'IA écrit…",
    'chat.error': "Je n'ai pas pu répondre. Réessaie dans un instant.",
    'chat.seeSkills': 'Voir mes compétences',
    'chat.extracting': 'Analyse de ton récit…',
    'chat.hint': 'Après 2 messages, tu peux voir tes compétences.',

    'skills.title': 'Mes compétences',
    'skills.empty': "Aucune compétence pour l'instant. Raconte une expérience à l'étape 1.",
    'skills.goChat': 'Aller au chat',
    'skills.level': 'Niveau',
    'skills.confidence': 'Confiance',
    'skills.proofs': 'preuve(s)',
    'skills.validations': 'validation(s)',
    'skills.pending': 'en attente',
    'skills.addProof': 'Ajouter une preuve',
    'skills.askValidation': 'Demander une validation',
    'skills.quote': 'Ton récit',
    'conf.1': 'Récit seul',
    'conf.2': 'Un peu prouvée',
    'conf.3': 'Plutôt fiable',
    'conf.4': 'Fiable',
    'conf.5': 'Très fiable',

    'proof.title': 'Ajouter une preuve',
    'proof.link': 'Un lien',
    'proof.text': 'Une description',
    'proof.linkPlaceholder': 'https://…',
    'proof.textPlaceholder': 'Décris ce qui prouve cette compétence…',
    'proof.save': 'Enregistrer',
    'proof.saved': 'Preuve ajoutée.',

    'val.title': 'Demander une validation',
    'val.who': 'Qui va confirmer ?',
    'val.role.proche': 'Un proche (famille, ami)',
    'val.role.encadrant': 'Un encadrant (club, association)',
    'val.role.institution': 'Une institution (école, organisme)',
    'val.create': 'Créer le lien',
    'val.ready': 'Envoie ce lien à la personne :',
    'val.whatsapp': 'Envoyer par WhatsApp',
    'val.message': 'Salut, peux-tu confirmer cette compétence pour moi ? Ça prend 30 secondes :',
    'val.close': 'Fermer',

    'cv.title': 'Mon CV',
    'cv.intro':
      'Seules les compétences confirmées par un tiers apparaissent dans ton CV, pour que ce soit crédible.',
    'cv.generate': 'Générer mon texte de CV',
    'cv.generating': 'Génération…',
    'cv.none': 'Aucune compétence validée pour le moment. Demande une validation à l’étape 2.',
    'cv.result': 'Ton texte',

    'pub.title': 'Peux-tu confirmer cette compétence ?',
    'pub.noAccount': 'Ça prend 30 secondes. Pas besoin de compte.',
    'pub.skill': 'Compétence',
    'pub.story': 'Ce que la personne a raconté',
    'pub.confirm': 'Je confirme',
    'pub.refuse': 'Je ne confirme pas',
    'pub.comment': 'Un mot en plus (facultatif)',
    'pub.thanksConfirm': 'Merci ! Ta confirmation a été enregistrée.',
    'pub.thanksRefuse': 'Merci pour ta réponse. Elle a été enregistrée.',
    'pub.done': 'Cette demande a déjà reçu une réponse.',
    'pub.invalid': "Ce lien n'est pas valide ou a expiré.",
    'pub.privacy':
      'Ta réponse sera visible sur le profil de la personne. Les données sont utilisées uniquement pour cette validation.',
  },
  en: {
    'app.name': 'DuoSkills',
    'app.tagline': 'What you can do has value. Prove it.',
    'lang.label': 'Language',
    'step.tell': 'Tell',
    'step.prove': 'Prove',
    'step.value': 'Showcase',
    'step.nav': 'Steps',
    'nav.prev': 'Back',
    'nav.next': 'Next',
    'common.retry': 'Try again',
    'common.cancel': 'Cancel',
    'common.copy': 'Copy',
    'common.copied': 'Copied',
    'common.loading': 'Loading…',
    'common.error': 'Something went wrong. Check your connection and try again.',

    'chat.title': 'Tell me about an experience',
    'chat.greeting':
      "Hi! Tell me about something you did and are proud of: sport, volunteering, helping at home, a personal project…",
    'chat.placeholder': 'Type your message…',
    'chat.send': 'Send',
    'chat.typing': 'The AI is typing…',
    'chat.error': "I couldn't answer. Please try again in a moment.",
    'chat.seeSkills': 'See my skills',
    'chat.extracting': 'Analysing your story…',
    'chat.hint': 'After 2 messages, you can see your skills.',

    'skills.title': 'My skills',
    'skills.empty': 'No skills yet. Tell an experience in step 1.',
    'skills.goChat': 'Go to chat',
    'skills.level': 'Level',
    'skills.confidence': 'Trust',
    'skills.proofs': 'proof(s)',
    'skills.validations': 'validation(s)',
    'skills.pending': 'pending',
    'skills.addProof': 'Add a proof',
    'skills.askValidation': 'Ask for a validation',
    'skills.quote': 'Your story',
    'conf.1': 'Story only',
    'conf.2': 'Slightly proven',
    'conf.3': 'Fairly reliable',
    'conf.4': 'Reliable',
    'conf.5': 'Very reliable',

    'proof.title': 'Add a proof',
    'proof.link': 'A link',
    'proof.text': 'A description',
    'proof.linkPlaceholder': 'https://…',
    'proof.textPlaceholder': 'Describe what proves this skill…',
    'proof.save': 'Save',
    'proof.saved': 'Proof added.',

    'val.title': 'Ask for a validation',
    'val.who': 'Who will confirm?',
    'val.role.proche': 'Someone close (family, friend)',
    'val.role.encadrant': 'A supervisor (club, association)',
    'val.role.institution': 'An institution (school, organisation)',
    'val.create': 'Create the link',
    'val.ready': 'Send this link to the person:',
    'val.whatsapp': 'Send on WhatsApp',
    'val.message': 'Hi, can you confirm this skill for me? It takes 30 seconds:',
    'val.close': 'Close',

    'cv.title': 'My CV',
    'cv.intro': 'Only skills confirmed by someone else appear in your CV, so it stays credible.',
    'cv.generate': 'Generate my CV text',
    'cv.generating': 'Generating…',
    'cv.none': 'No validated skill yet. Ask for a validation in step 2.',
    'cv.result': 'Your text',

    'pub.title': 'Can you confirm this skill?',
    'pub.noAccount': 'It takes 30 seconds. No account needed.',
    'pub.skill': 'Skill',
    'pub.story': 'What the person told us',
    'pub.confirm': 'I confirm',
    'pub.refuse': "I don't confirm",
    'pub.comment': 'A word more (optional)',
    'pub.thanksConfirm': 'Thank you! Your confirmation was saved.',
    'pub.thanksRefuse': 'Thank you for your answer. It was saved.',
    'pub.done': 'This request has already been answered.',
    'pub.invalid': 'This link is not valid or has expired.',
    'pub.privacy':
      "Your answer will be visible on the person's profile. Data is used only for this validation.",
  },
}

const LangContext = createContext(null)

function initialLang() {
  try {
    const q = new URLSearchParams(window.location.search).get('lang')
    if (q === 'fr' || q === 'en') return q
    const saved = localStorage.getItem('duoskills_lang')
    if (saved === 'fr' || saved === 'en') return saved
  } catch {
    /* pas de stockage */
  }
  return 'fr'
}

export function LangProvider({ children }) {
  const [lang, setLang] = useState(initialLang)

  useEffect(() => {
    document.documentElement.lang = lang
    try {
      localStorage.setItem('duoskills_lang', lang)
    } catch {
      /* pas de stockage */
    }
  }, [lang])

  const t = useCallback(
    (key, vars) => {
      let s = dict[lang][key] ?? dict.fr[key] ?? key
      if (vars) for (const k of Object.keys(vars)) s = s.replace(`{${k}}`, vars[k])
      return s
    },
    [lang]
  )

  return <LangContext.Provider value={{ lang, setLang, t }}>{children}</LangContext.Provider>
}

export function useT() {
  return useContext(LangContext)
}
