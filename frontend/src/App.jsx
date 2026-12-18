import { useState } from 'react'
import { LangProvider, useT } from './i18n.jsx'
import LangSwitch from './components/LangSwitch.jsx'
import Raconter from './pages/Raconter.jsx'
import Prouver from './pages/Prouver.jsx'
import Valoriser from './pages/Valoriser.jsx'
import ValidationPublic from './pages/ValidationPublic.jsx'

const STEPS = ['tell', 'prove', 'value']

function Shell() {
  const { t } = useT()
  const [current, setCurrent] = useState(0)
  const [messages, setMessages] = useState([]) // gardé ici pour ne pas perdre le chat en changeant d'étape

  return (
    <div className="app">
      <header className="header">
        <div className="logo" aria-hidden="true">D</div>
        <h1>Duo<span>Skills</span></h1>
        <LangSwitch />
        <p className="tagline">{t('app.tagline')}</p>
      </header>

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
          <Raconter messages={messages} setMessages={setMessages} onDone={() => setCurrent(1)} />
        </div>
        <div className="panel" hidden={current !== 1}>
          <Prouver active={current === 1} goChat={() => setCurrent(0)} />
        </div>
        <div className="panel" hidden={current !== 2}>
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

export default function App() {
  const match = window.location.pathname.match(/^\/v\/([^/]+)\/?$/)
  return <LangProvider>{match ? <ValidationPublic token={match[1]} /> : <Shell />}</LangProvider>
}
