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
