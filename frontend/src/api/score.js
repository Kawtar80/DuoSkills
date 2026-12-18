// Score de confiance SIMULÉ (la vraie fonction est écrite par A côté backend).
// Règles du tableau : récit = 1, preuve +1, proche +1, encadrant ou institution +2, plafonné à 5.
export function mockScore(competence) {
  let score = 1
  if ((competence.proofs || []).length > 0) score += 1
  const confirmed = (competence.validations || []).filter((v) => v.status === 'confirmed')
  if (confirmed.some((v) => v.role === 'proche')) score += 1
  if (confirmed.some((v) => v.role === 'encadrant' || v.role === 'institution')) score += 2
  return Math.min(score, 5)
}
