# Contrat API : proposition de B (à valider avec A et C)

Tout ce que le front appelle. Si A ou C changent un nom de champ, ils le disent ici avant de coder.
Le front utilise `session_id` (UUID généré côté navigateur), pas de compte. `lang` vaut `fr` ou `en`.

## Format JSON d'une compétence

```json
{
  "id": "uuid",
  "ref_id": "teaching",
  "name": { "fr": "Transmettre et expliquer", "en": "Teach and explain" },
  "level": 2,
  "justification": { "fr": "une phrase", "en": "one sentence" },
  "evidence_quote": "phrase exacte de l'élève",
  "score": 3,
  "proofs": [{ "id": "uuid", "type": "link", "value": "https://..." }],
  "validations": [
    { "id": "token-uuid", "role": "proche", "status": "pending", "comment": "" }
  ]
}
```

- `level` et `score` : entiers de 1 à 5. `level` vient de /extract (C), `score` est recalculé par le backend (A).
- `proofs[].type` : `link` ou `text`.
- `validations[].role` : `proche`, `encadrant` ou `institution`.
- `validations[].status` : `pending`, `confirmed` ou `refused`.
- Règle du score : récit 1, preuve +1, proche confirmé +1, encadrant ou institution confirmé +2, plafond 5.

## Endpoints

| Méthode | Route | Corps / paramètres | Réponse | Qui |
|---|---|---|---|---|
| POST | `/chat` | `{session_id, message, lang}` | `{reply}` | C |
| POST | `/extract` | `{session_id, lang}` | `{competences: [...]}` | C |
| GET | `/profile?session_id=` | | `{competences: [...]}` avec `score` | A |
| POST | `/proof` | `{session_id, competence_id, type, value}` | `{competence}` | B |
| POST | `/validation-link` | `{session_id, competence_id, role}` | `{token, url}` | B |
| GET | `/validation/{token}` | | `{competence: {name, evidence_quote, justification}, role, status}` | B |
| POST | `/validation/{token}` | `{decision: "confirm"\|"refuse", comment}` | `{status}` | B |
| POST | `/generate-cv` | `{session_id, lang}` | `{text}` (compétences validées seulement) | C |

Erreurs : code HTTP 4xx/5xx avec `{"detail": "message"}`. Le front affiche un message générique traduit et un bouton « Réessayer ».
Un token déjà utilisé renvoie 409. Un token inconnu renvoie 404.
CORS : autoriser l'URL du front (dev : `http://localhost:5173`).

## Côté front

- `VITE_USE_MOCK=true` (défaut) : tout marche sans backend, avec une API simulée dans `src/api/mock.js`.
- `VITE_USE_MOCK=false` et `VITE_API_URL=...` : appelle le vrai backend (`src/api/http.js`).
- La page publique de validation est servie sur `/v/{token}`.
- Le simulateur garde les données dans le navigateur : il ne marche pas entre deux téléphones. Pour tester avec un vrai proche, il faut le vrai backend.
