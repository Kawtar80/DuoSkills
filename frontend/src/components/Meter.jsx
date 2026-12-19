// Affiche n/5 avec des points ET du texte (jamais la couleur seule).
export function Meter({ value, label }) {
  return (
    <span className="meter" role="img" aria-label={`${label} ${value}/5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <span key={i} className={i <= value ? 'dot on' : 'dot'} style={{ '--n': i }} aria-hidden="true" />
      ))}
    </span>
  )
}

export function Stars({ value, label }) {
  return (
    <span className="stars" role="img" aria-label={`${label} ${value}/5`}>
      <span aria-hidden="true">{'★'.repeat(value) + '☆'.repeat(5 - value)}</span>
    </span>
  )
}

// Score de confiance du backend A : toujours sur 100, avec la valeur écrite à côté de la barre.
export function ScoreBar({ value, label }) {
  const score = Math.max(0, Math.min(100, Number(value) || 0))
  return (
    <span className="scorebar">
      <span
        className="scorebar-track"
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={score}
      >
        <span className="scorebar-fill" style={{ width: `${score}%` }} />
      </span>
      <strong className="scorebar-value">{score}/100</strong>
    </span>
  )
}

// Niveaux de A, du plus faible au plus fort (StudentSkill.level).
export const LEVELS = ['BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT']

// Niveau déclaré : position sur 4 (points) ET libellé.
export function LevelDots({ level, label, text }) {
  const rank = LEVELS.indexOf(level) + 1
  return (
    <span className="level" role="img" aria-label={`${label} : ${text}`}>
      <span className="meter" aria-hidden="true">
        {LEVELS.map((l, i) => (
          <span key={l} className={i < rank ? 'dot on' : 'dot'} style={{ '--n': i + 1 }} />
        ))}
      </span>
      <span className="level-text" aria-hidden="true">
        {text}
      </span>
    </span>
  )
}
