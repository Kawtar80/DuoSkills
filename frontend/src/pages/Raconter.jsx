import { useEffect, useRef, useState } from 'react'
import api, { getSessionId } from '../api/index.js'
import { useT } from '../i18n.jsx'

export default function Raconter({ messages, setMessages, onDone }) {
  const { t, lang } = useT()
  const [text, setText] = useState('')
  const [typing, setTyping] = useState(false)
  const [error, setError] = useState('')
  const [extracting, setExtracting] = useState(false)
  const endRef = useRef(null)

  const userCount = messages.filter((m) => m.role === 'user').length

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages, typing, error])

  async function send(e) {
    e.preventDefault()
    const message = text.trim()
    if (!message || typing) return
    setText('')
    setError('')
    setMessages((m) => [...m, { role: 'user', content: message }])
    setTyping(true)
    try {
      const { reply } = await api.chat({ sessionId: getSessionId(), message, lang })
      setMessages((m) => [...m, { role: 'assistant', content: reply }])
    } catch {
      setError(t('chat.error'))
    } finally {
      setTyping(false)
    }
  }

  async function seeSkills() {
    setError('')
    setExtracting(true)
    try {
      await api.extract({ sessionId: getSessionId(), lang })
      onDone()
    } catch {
      setError(t('common.error'))
    } finally {
      setExtracting(false)
    }
  }

  return (
    <section className="card chat" aria-labelledby="chat-title">
      <h2 id="chat-title">{t('chat.title')}</h2>

      <div className="chat-log" role="log" aria-live="polite">
        <div className="bubble assistant" dir="auto">
          {t('chat.greeting')}
        </div>
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`} dir="auto">
            {m.content}
          </div>
        ))}
        {typing && (
          <div className="bubble assistant typing" role="status">
            <span className="dots" aria-hidden="true">
              <i></i>
              <i></i>
              <i></i>
            </span>
            <span className="sr-only">{t('chat.typing')}</span>
          </div>
        )}
        {error && (
          <p className="inline-error" role="alert">
            {error}
          </p>
        )}
        <div ref={endRef} />
      </div>

      {userCount >= 2 ? (
        <button type="button" className="btn wide accent" onClick={seeSkills} disabled={extracting}>
          {extracting ? t('chat.extracting') : t('chat.seeSkills')}
        </button>
      ) : (
        <p className="hint">{t('chat.hint')}</p>
      )}

      <form className="composer" onSubmit={send}>
        <input
          type="text"
          aria-label={t('chat.placeholder')}
          placeholder={t('chat.placeholder')}
          value={text}
          onChange={(e) => setText(e.target.value)}
          dir="auto"
        />
        <button type="submit" className="btn" disabled={typing || !text.trim()}>
          {t('chat.send')}
        </button>
      </form>
    </section>
  )
}
