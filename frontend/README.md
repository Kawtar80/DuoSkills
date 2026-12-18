# DuoSkills : front (tâches de B)

```
npm install
npm run dev      # http://localhost:5173
npm run build
```

Par défaut le front tourne avec une API simulée (aucun backend nécessaire). Pour brancher le vrai backend,
copier `.env.example` vers `.env` et mettre `VITE_USE_MOCK=false` et `VITE_API_URL=<url de A>`.

- Contrat des endpoints et format JSON d'une compétence : `docs/API_CONTRAT.md`
- Textes FR/EN provisoires : `src/i18n.jsx` (C livrera les textes finaux)
- Page publique de validation : `/v/{token}`

## Backend de B (`backend/`)
```
cd backend
pip install -r requirements.txt
python seed_demo.py                       # 1 compétence de démo (session « demo-session »)
FRONTEND_URL=http://localhost:5173 uvicorn main:app --reload --port 8000
python -m pytest -q                       # 12 tests
```
Endpoints de B : `/proof`, `/validation-link`, `GET|POST /validation/{token}`.
`/profile` et `score.py` sont des **versions provisoires** : A les remplace par les siens (même format JSON).
Variables : `FRONTEND_URL` (liens générés), `CORS_ORIGINS`, `DUOSKILLS_DB`.

Tester avec un vrai proche : lancer le backend, mettre `VITE_USE_MOCK=false` + `VITE_API_URL`,
puis dans la console du navigateur `localStorage.setItem('duoskills_session','demo-session')`.

## Déjà fait (B)
Setup, navigation 3 étapes, thème, écran chat, écran « mes compétences », écran preuves,
demande de validation (lien + WhatsApp), page publique de validation, sélecteur FR/EN,
états chargement/erreur/vide, endpoints preuves + validation (testés), accessibilité de la fenêtre
du bas (focus, Échap), unités mobiles (dvh), redirection `/v/{token}` pour l'hébergement.

## Reste à faire (B)
Brancher sur /chat, /extract, /profile de A et C ; textes finaux de C (J10) ; test sur vrais téléphones ;
chronométrer le parcours de 3 minutes (J13) ; répétitions.
