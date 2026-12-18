import { useCallback, useState } from 'react'
import { LangProvider, useT } from './i18n.jsx'
import LangSwitch from './components/LangSwitch.jsx'
import { ErrorBox, Loading } from './components/States.jsx'
import { AuthProvider, useAuth } from './auth/AuthContext.jsx'
import { useMock } from './api/index.js'
import Auth from './pages/Auth.jsx'
import Raconter from './pages/Raconter.jsx'
import Prouver from './pages/Prouver.jsx'
import MySkills from './pages/MySkills.jsx'
import MyExperiences from './pages/MyExperiences.jsx'
import MyVerifications from './pages/MyVerifications.jsx'
import RecommenderSpace from './pages/RecommenderSpace.jsx'
import Valoriser from './pages/Valoriser.jsx'
import ValidationPublic from './pages/ValidationPublic.jsx'

const STEPS = ['tell', 'prove', 'value']

// Compte connecté (mode réel uniquement) : nom, rôle et déconnexion.
function UserBar() {
  const { t } = useT()
  const { account, logout } = useAuth()
  if (!account) return null
  return (
    <div className="userbar">
      <span>
        {account.name} · {t(`auth.role.${account.role}`)}
      </span>
      <button type="button" className="btn ghost" onClick={logout}>
        {t('auth.logout')}
      </button>
    </div>
  )
}

function Header() {
  const { t } = useT()
  return (
    <header className="header">
      <div className="logo" aria-hidden="true">D</div>
      <h1>Duo<span>Skills</span></h1>
      <LangSwitch />
      <p className="tagline">{t('app.tagline')}</p>
      <UserBar />
    </header>
  )
}

// Recommandeur connecté : les vérifications qui lui sont confiées (mode réel uniquement).
function RecommenderHome() {
  return (
    <main>
      <RecommenderSpace />
    </main>
  )
}

// Mode réel : signale une fonctionnalité qui tourne encore sur l'API simulée,
// pour ne jamais présenter ces données comme celles du backend.
function SimulatedNotice() {
  const { t } = useT()
  if (useMock) return null
  return (
    <p className="state simulated" role="note">
      {t('demo.simulated')}
    </p>
  )
}

function Shell() {
  const { t } = useT()
  const [current, setCurrent] = useState(0)
  const [messages, setMessages] = useState([]) // gardé ici pour ne pas perdre le chat en changeant d'étape
  const [dataVersion, setDataVersion] = useState(0) // mode réel : recharge ensemble compétences, expériences et vérifications
  const bumpData = useCallback(() => setDataVersion((v) => v + 1), [])

  return (
    <div className="app">
      <Header />

      <nav aria-label={t('step.nav')}>
        <ol className="stepper" style={{ '--i': current }}>
          {STEPS.map((id, i) => (
            <li key={id} className={i === current ? 'active' : i < current ? 'done' : ''}>
              <button type="button" onClick={() => setCurrent(i)} aria-current={i === current ? 'step' : undefined}>
                <span className="num">{i + 1}</span>
                {t(`step.${id}`)}
              </button>
            </li>
          ))}
        </ol>
      </nav>

      <main>
        <div className="panel" hidden={current !== 0}>
          <SimulatedNotice />
          <Raconter messages={messages} setMessages={setMessages} onDone={() => setCurrent(1)} />
        </div>
        <div className="panel" hidden={current !== 1}>
          {useMock ? (
            <Prouver active={current === 1} goChat={() => setCurrent(0)} />
          ) : (
            <>
              <MySkills active={current === 1} version={dataVersion} onChanged={bumpData} />
              <MyExperiences active={current === 1} version={dataVersion} onChanged={bumpData} />
              <MyVerifications active={current === 1} version={dataVersion} onChanged={bumpData} />
            </>
          )}
        </div>
        <div className="panel" hidden={current !== 2}>
          <SimulatedNotice />
          <Valoriser />
        </div>

        <div className="actions">
          <button
            type="button"
            className="btn ghost"
            onClick={() => setCurrent((c) => c - 1)}
            disabled={current === 0}
          >
            {t('nav.prev')}
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => setCurrent((c) => c + 1)}
            disabled={current === STEPS.length - 1}
          >
            {t('nav.next')}
          </button>
        </div>
      </main>
    </div>
  )
}

// Choix de l'écran selon l'état de connexion. En mode mock, l'application est inchangée.
function Root() {
  const { t } = useT()
  const { status, account, retry, logout } = useAuth()

  if (status === 'mock') return <Shell />
  if (status === 'authenticated') {
    return account.role === 'student' ? (
      <Shell />
    ) : (
      <div className="app">
        <Header />
        <RecommenderHome />
      </div>
    )
  }
  return (
    <div className="app">
      <Header />
      {status === 'checking' && (
        <main className="card">
          <Loading />
        </main>
      )}
      {status === 'unreachable' && (
        <main className="card">
          <ErrorBox message={t('auth.error.network')} onRetry={retry} />
          <button type="button" className="btn ghost wide" onClick={logout}>
            {t('auth.logout')}
          </button>
        </main>
      )}
      {status === 'anonymous' && <Auth />}
    </div>
  )
}

// Mode réel : la validation anonyme par lien (/v/{token}) du prototype n'existe pas dans le
// backend A, où une vérification est faite par un recommandeur connecté à son compte.
// Cette page l'explique au lieu d'afficher des données simulées.
function LinkValidationUnavailable() {
  const { t } = useT()
  return (
    <div className="app">
      <Header />
      <main className="card">
        <h2>{t('link.title')}</h2>
        <p>{t('link.text')}</p>
        <a className="btn wide" href="/">
          {t('link.home')}
        </a>
      </main>
    </div>
  )
}

export default function App() {
  const match = window.location.pathname.match(/^\/v\/([^/]+)\/?$/)
  return (
    <LangProvider>
      {match && !useMock ? (
        <AuthProvider>
          <LinkValidationUnavailable />
        </AuthProvider>
      ) : match ? (
        <ValidationPublic token={match[1]} />
      ) : (
        <AuthProvider>
          <Root />
        </AuthProvider>
      )}
    </LangProvider>
  )
}
