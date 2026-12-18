# DuoSkills : frontend

Application React 18 + Vite 6. Le prototype d'origine a été conçu et développé par **B** (voir
« Historique : prototype de B » plus bas) ; il a ensuite été adapté au backend A.

Elle fonctionne selon deux modes, choisis à la compilation :

| Mode | Variables | Usage |
|---|---|---|
| **Simulé** (défaut) | `VITE_USE_MOCK=true` | Démonstration sans backend : données gardées dans le navigateur (`src/api/mock.js`). |
| **Réel** | `VITE_USE_MOCK=false` et `VITE_API_URL=<URL du backend A>` | Connexion obligatoire, données du backend A (`src/api/http.js`). |

## Prérequis

- Node.js 22 LTS et npm 10 (installation sans `sudo` possible avec nvm).

## Lancement

```bash
cd frontend
npm install            # ou npm ci pour respecter exactement package-lock.json
npm run dev            # http://localhost:5173 (mode simulé par défaut)
npm run build          # compilation dans dist/
npm run preview        # sert la compilation sur http://localhost:4173
```

### Mode réel en local

1. Lancer le backend A (voir `backend/README.md`) sur `http://127.0.0.1:8000`, avec
   `CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173` dans `backend/.env`
   (c'est la valeur de `backend/.env.exemple`).
2. Créer `frontend/.env` :

   ```bash
   cp .env.example .env
   # puis dans .env :
   # VITE_USE_MOCK=false
   # VITE_API_URL=http://127.0.0.1:8000
   ```

3. `npm run dev`, puis créer un compte élève ou recommandeur depuis l'écran de connexion.

`vite.config.js` refuse de démarrer ou de compiler une configuration incohérente : mode réel sans
`VITE_API_URL`, `http://` en production (hors `localhost`), variable `VITE_*` portant un nom de secret.
Toute variable `VITE_*` est copiée en clair dans le code envoyé au navigateur : aucun secret ne doit y figurer.

## Ce que fait le mode réel

| Écran | Rôle | Fonctionnalités | Routes de A |
|---|---|---|---|
| Connexion / inscription | tous | comptes élève et recommandeur, jeton JWT gardé dans `sessionStorage` | `/auth/*`, `/accounts/me` |
| Prouver : mes compétences | élève | catalogue, ajout avec niveau, score de confiance sur 100 et son détail | `/skills`, `/students/me/skills` |
| Prouver : mes expériences | élève | expériences, compétences liées, preuves et leur statut | `/experiences`, `/evidences` |
| Prouver : mes vérifications | élève | demande à un recommandeur, documents joints par justification, historique, signatures | `/recommenders/lookup`, `/verifications`, `/documents`, `/signatures` |
| Espace recommandeur | recommandeur | demandes reçues, examen des preuves et documents, avis d'authenticité, décisions, clôture, annulation | `/verifications`, `/documents`, `/signatures` |

Le détail des routes, des champs et des erreurs est dans [docs/API_CONTRAT.md](docs/API_CONTRAT.md).

Restent **simulés** en mode réel, avec un bandeau qui le signale :

- **Raconter** (chat IA, extraction des compétences) et **Valoriser** (CV) : en attente du travail de C ;
  aucune route correspondante dans A.
- La validation anonyme par lien `/v/{token}` du prototype n'existe pas dans A : en mode réel,
  cette adresse affiche une page d'information.

## Organisation

```
frontend/
├── src/
│   ├── api/
│   │   ├── http.js           # client du backend A (jeton, erreurs, pagination, multipart)
│   │   ├── session.js        # session JWT (sessionStorage, expiration)
│   │   ├── index.js          # choix du mode simulé ou réel
│   │   ├── mock.js           # API simulée du prototype
│   │   ├── prototypeHttp.js  # client du contrat du prototype de B (non utilisé avec A)
│   │   └── score.js          # score sur 5 du prototype (mode simulé uniquement)
│   ├── auth/AuthContext.jsx  # état de connexion
│   ├── pages/                # écrans (Auth, MySkills, MyExperiences, MyVerifications, RecommenderSpace…)
│   ├── components/           # composants communs
│   ├── i18n.jsx              # textes FR / EN
│   └── App.jsx
├── public/                   # _redirects et _headers (Netlify)
├── docs/
│   ├── API_CONTRAT.md        # contrat de l'API de A (+ proposition initiale de B en annexe)
│   └── DEPLOIEMENT.md        # mise en ligne frontend et backend
├── vercel.json               # réécriture vers index.html et en-têtes de sécurité (Vercel)
├── vite.config.js            # contrôle de la configuration
└── .env.example              # modèle de configuration
```

## Déploiement

Voir [docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md) : variables de production, hébergement statique,
CORS, et différence entre intégrité d'un fichier, avis du recommandeur et vérification indépendante.

## Limites connues

- Le serveur de développement (`npm run dev`) n'écoute que sur `localhost` : ne pas l'exposer au réseau
  (`--host`). Il ne sert jamais en production, où seuls les fichiers compilés sont publiés.
  Vite 6.4.6 corrige les vulnérabilités signalées par `npm audit` sur Vite 5 et esbuild (0 vulnérabilité).
- Les noms de compétences ne sont pas traduits : le catalogue de A est monolingue.
- La déconnexion efface la session du navigateur ; le jeton reste valide côté serveur jusqu'à son expiration.

## Historique : prototype de B

L'archive d'origine `duoskills_B (1).zip` est conservée telle quelle dans ce dossier. Son backend
prototype (`/proof`, `/validation-link`, `/validation/{token}`, `/profile`) n'a pas été intégré :
le backend A le remplace.

Travail réalisé par B dans le prototype : installation, navigation en 3 étapes, thème, écran de chat,
écran « mes compétences », écran des preuves, demande de validation (lien + WhatsApp), page publique de
validation, sélecteur FR/EN, états chargement/erreur/vide, endpoints preuves et validation (testés),
accessibilité de la fenêtre du bas (focus, Échap), unités mobiles (dvh), redirection `/v/{token}` pour
l'hébergement.

Prévu par B et encore à faire : branchement sur le chat et l'extraction de C, textes finaux de C,
test sur de vrais téléphones, chronométrage du parcours de 3 minutes, répétitions.
