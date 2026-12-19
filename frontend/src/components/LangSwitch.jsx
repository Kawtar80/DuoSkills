import { useT } from '../i18n.jsx'

export default function LangSwitch() {
  const { lang, setLang, t } = useT()
  return (
    <div className="lang-switch" role="group" aria-label={t('lang.label')}>
      {['fr', 'en'].map((code) => (
        <button
          key={code}
          type="button"
          aria-pressed={lang === code}
          className={lang === code ? 'on' : ''}
          onClick={() => setLang(code)}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  )
}
