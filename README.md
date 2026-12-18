# DuoSkills

Plateforme qui aide les lycéens et les étudiants à identifier, documenter et faire vérifier les compétences
acquises hors des relevés de notes (sport, bénévolat, projets personnels, responsabilités familiales…).
Interface en français et en anglais.

## Architecture

```
Navigateur ──► frontend/  (React 18 + Vite 6, fichiers statiques)
                  │  HTTPS, JSON, jeton JWT dans l'en-tête Authorization
                  ▼
               backend/   (FastAPI + SQLAlchemy + SQLite)
                  ├── base SQLite : 19 tables, 36 triggers d'intégrité
                  └── documents déposés (stockage local, empreinte SHA-256)
```

| Partie | Rôle | Documentation |
|---|---|---|
| `backend/` (backend A) | Référence des données et des règles : comptes et JWT, compétences, expériences, preuves, vérifications, documents, signatures HMAC, historique non modifiable, score de confiance sur 100 | [backend/README.md](backend/README.md) |
| `frontend/` | Interface élève et recommandeur. Prototype d'origine conçu et développé par **B**, puis adapté au backend A. Mode **simulé** (démonstration sans backend) ou mode **réel** (backend A) | [frontend/README.md](frontend/README.md) |
| Contrat d'API | Routes, champs, rôles et erreurs du backend A | [frontend/docs/API_CONTRAT.md](frontend/docs/API_CONTRAT.md) |
| Déploiement | Variables de production, base neuve, CORS, HTTPS, vérifications après mise en ligne | [frontend/docs/DEPLOIEMENT.md](frontend/docs/DEPLOIEMENT.md) |

Les règles métier (verrouillage des preuves, vérification, signatures, historique, droits d'accès) sont
appliquées **par le backend**, jamais seulement par l'interface.

Fonctionnalités encore simulées : le chat IA, l'extraction de compétences et la génération de CV
(travail de C, non livré). Le backend A n'a pas de route pour elles.

## Prérequis (Ubuntu)

- Python 3.12 avec `venv` (`sudo apt install python3-venv` si nécessaire).
- Node.js 22 LTS et npm 10 (par exemple avec nvm, sans `sudo`).
- `sqlite3` en ligne de commande, pour créer la base (`sudo apt install sqlite3`).

## Démarrage en local

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.exemple .env      # puis remplacer les deux secrets (voir backend/README.md)

# Créer la base AVANT le premier lancement, et seulement si elle n'existe pas encore :
test -f database/duoskills.db || sqlite3 database/duoskills.db < database/duoskills_schema.sql

uvicorn app.main:app --reload     # http://127.0.0.1:8000/docs
```

Sans base créée au préalable, SQLite créerait un fichier vide au premier lancement et l'API répondrait
par des erreurs 500.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173, mode simulé
```

Pour utiliser le backend A, créer `frontend/.env` à partir de `frontend/.env.example` avec
`VITE_USE_MOCK=false` et `VITE_API_URL=http://127.0.0.1:8000`, puis relancer `npm run dev`.
L'origine `http://localhost:5173` est déjà autorisée par le `CORS_ALLOWED_ORIGINS` de `backend/.env.exemple`.

## Tests

```bash
# Depuis la racine du dépôt (chaque ligne s'exécute dans son propre sous-shell)
(cd backend && .venv/bin/python -m pytest)    # chaque test utilise une base temporaire
(cd frontend && npm run build)                # compilation du mode simulé
```

## Sécurité et données

- Les secrets restent dans `backend/.env`, jamais dans Git ni dans une variable `VITE_*` du frontend.
- Ignorés par Git : `.env`, bases `*.db`, `backend/storage/` (documents déposés), `frontend/dist/`, `node_modules/`.
- Comptes recommandeurs sans vérification d'identité : un score ou une signature valide prouve qu'un compte
  DuoSkills s'est porté garant, pas l'identité réelle de la personne. Voir les limites dans
  [backend/DEVELOPMENT_NOTES.md](backend/DEVELOPMENT_NOTES.md) et [frontend/docs/DEPLOIEMENT.md](frontend/docs/DEPLOIEMENT.md).

## Structure du dépôt

```
DuoSkills/
├── backend/          # API FastAPI (app/), schéma SQL (database/), tests (tests/), notes de développement
├── frontend/         # application React/Vite, docs/, archive d'origine du prototype de B
└── README.md
```
