import { useT } from '../i18n.jsx'

export function Loading({ label }) {
  const { t } = useT()
  return (
    <p className="state" role="status">
      {label || t('common.loading')}
    </p>
  )
}

export function ErrorBox({ message, onRetry }) {
  const { t } = useT()
  return (
    <div className="state state-error" role="alert">
      <p>{message || t('common.error')}</p>
      {onRetry && (
        <button type="button" className="btn ghost" onClick={onRetry}>
          {t('common.retry')}
        </button>
      )}
    </div>
  )
}

export function Empty({ message, actionLabel, onAction }) {
  return (
    <div className="state">
      <p>{message}</p>
      {onAction && (
        <button type="button" className="btn" onClick={onAction}>
          {actionLabel}
        </button>
      )}
    </div>
  )
}
