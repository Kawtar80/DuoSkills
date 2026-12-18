# Déploiement de DuoSkills

Ce guide décrit la mise en ligne du frontend (React + Vite) et du backend A (FastAPI + SQLite).
Il ne déploie rien : chaque mise en ligne doit être décidée par l'équipe.

## 1. Architecture

| Partie | Contenu | Hébergement |
|---|---|---|
| Frontend | Fichiers statiques produits par `npm run build` (`frontend/dist`) | Hébergeur statique : Vercel (`vercel.json`) ou Netlify (`public/_redirects`, `public/_headers`) |
| Backend A | API FastAPI lancée par `uvicorn` | Serveur ou service Python avec **disque persistant** (base SQLite et documents) |

Le navigateur appelle directement le backend : l'origine exacte du frontend doit être autorisée
par le CORS du backend, et le backend doit être servi en HTTPS.

## 2. Backend A

### Variables d'environnement de production

À définir dans l'environnement du service (hébergeur, unité systemd, conteneur), jamais dans Git.
Le modèle est `backend/.env.exemple`.

A lit aussi `backend/.env` s'il existe, mais les variables de l'environnement sont prioritaires
(`load_dotenv(override=False)` dans `app/core/config.py`). **Ne jamais copier le `backend/.env` de
développement sur le serveur** : il contient les secrets de développement, qui seraient alors utilisés
en production pour toute variable oubliée. Définir `DATABASE_URL` et `DOCUMENT_STORAGE_DIR` dans
l'environnement du service (et pas seulement dans un fichier `.env`) : le script de démarrage ci-dessous
les vérifie avant de lancer A.

| Variable | Obligatoire | Valeur de production |
|---|---|---|
| `JWT_SECRET_KEY` | oui | Nouvelle valeur aléatoire, 32 caractères minimum. Ne jamais réutiliser la valeur de développement. |
| `SIGNATURE_SECRET_KEY` | oui | Autre valeur aléatoire, différente de `JWT_SECRET_KEY`. **À sauvegarder** : la changer rend les signatures existantes invérifiables. |
| `SIGNATURE_KEY_ID` | non | Identifiant de la clé de signature (défaut `server-hmac-v1`). Ne plus le changer après la mise en ligne : les signatures existantes deviendraient invalides. |
| `CORS_ALLOWED_ORIGINS` | oui en pratique | Origine exacte du frontend, ex. `https://duoskills.exemple.fr`. Sans `*`, sans chemin, sans `/` final. Plusieurs origines : séparées par des virgules. |
| `DATABASE_URL` | **oui** | Chemin **absolu** vers la base de production : `sqlite:////srv/duoskills/data/duoskills.db` (quatre `/` : trois pour le format, un pour la racine). Voir « Si `DATABASE_URL` est absente ou incorrecte ». |
| `DOCUMENT_STORAGE_DIR` | oui en pratique | Chemin **absolu** vers un dossier persistant, hors de tout dossier public, ex. `/srv/duoskills/documents`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | non | Durée de validité d'une connexion (défaut 60). |
| `MAX_UPLOAD_SIZE_BYTES` | non | Taille maximale d'un document (défaut 10 Mo). |

Générer chaque secret :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Ce que A contrôle lui-même au démarrage, et ce qu'il ne contrôle pas :

- A refuse de démarrer si `JWT_SECRET_KEY` ou `SIGNATURE_SECRET_KEY` manque ou fait moins de 32 caractères.
- A **ne vérifie pas** que `JWT_SECRET_KEY` et `SIGNATURE_SECRET_KEY` sont différentes : c'est à l'équipe
  de générer deux valeurs distinctes. Une même valeur affaiblirait la séparation entre connexions et signatures.
- A refuse de démarrer si `CORS_ALLOWED_ORIGINS` contient `*` ou une origine mal formée.
- Si `CORS_ALLOWED_ORIGINS` est **vide ou absente**, A démarre sans aucune autorisation CORS : l'API
  répond toujours (par exemple à `curl`), mais le navigateur bloque tous les appels du frontend.
- Un chemin relatif dans `DATABASE_URL` ou `DOCUMENT_STORAGE_DIR` est résolu depuis le dossier où l'on
  lance uvicorn, pas depuis `backend/` : d'où l'obligation de chemins absolus.

### Si `DATABASE_URL` est absente ou incorrecte

A lit `DATABASE_URL` dans `app/core/config.py` et crée le moteur SQLAlchemy avec cette valeur au démarrage.
Il ne refuse pas de démarrer quand elle manque :

| Situation | Comportement réel de A |
|---|---|
| Variable absente | A utilise sans avertissement `backend/database/duoskills.db`. |
| Dossier du projet copié tel quel sur le serveur (copie, archive, `rsync`) | Ce fichier est la base de **développement** : A sert ses données en production. |
| Projet récupéré avec `git clone` | Les bases ne sont pas suivies par Git : SQLite crée un fichier `duoskills.db` **vide**, sans tables. A démarre, `/db-check` répond 200, mais toutes les requêtes métier (inscription, connexion…) échouent en **500**. |
| Variable définie mais vide (`DATABASE_URL=`) | A refuse de démarrer (`Could not parse SQLAlchemy URL`). |
| Chemin vers un fichier inexistant | Même effet que le `git clone` : base vide créée, erreurs 500. |

`/db-check` ne prouve donc pas que la base est la bonne : seul le contrôle des tables ci-dessous le fait.

### Base de données de production

Créer une base **neuve** à partir du schéma (19 tables, 36 triggers). Ne jamais copier
`backend/database/duoskills.db` ni `duoskills_test.db` : elles contiennent des données de développement.

```bash
# 1. Créer les dossiers de destination (la base et les documents)
mkdir -p /srv/duoskills/data /srv/duoskills/documents
chmod 700 /srv/duoskills/data /srv/duoskills/documents

# 2. Créer la base à partir du schéma (refuse d'écraser une base existante : « table Student already exists »)
cd backend
python3 -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.executescript(open('database/duoskills_schema.sql',encoding='utf-8').read()); c.close()" /srv/duoskills/data/duoskills.db

# 3. Vérifier la base : doit afficher « 19 tables, 36 triggers »
python3 -c "import sqlite3,sys; c=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro', uri=True); q=lambda t: c.execute('select count(*) from sqlite_master where type=? and name not like ?', (t,'sqlite_%')).fetchone()[0]; print(q('table'), 'tables,', q('trigger'), 'triggers')" /srv/duoskills/data/duoskills.db
```

A crée lui-même `DOCUMENT_STORAGE_DIR` au premier dépôt s'il n'existe pas ; le créer à l'avance permet
d'en choisir l'emplacement et les droits (lisible uniquement par l'utilisateur qui exécute A).

Sauvegarder régulièrement ensemble la base, le dossier `DOCUMENT_STORAGE_DIR` et la valeur de
`SIGNATURE_SECRET_KEY` : les signatures dépendent des trois.

### Démarrage

Installation (une fois) :

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Démarrage par un script placé sur le serveur (par exemple `/srv/duoskills/start-backend.sh`, hors du dépôt),
qui refuse de lancer A si la base n'est pas la bonne :

```bash
#!/usr/bin/env bash
set -euo pipefail

# Garde DATABASE_URL : présente, absolue, base existante et complète
: "${DATABASE_URL:?DATABASE_URL manquante : refus de démarrer}"
case "$DATABASE_URL" in
  sqlite:////*) ;;
  *) echo "DATABASE_URL doit être un chemin absolu (sqlite:////...)" >&2; exit 1 ;;
esac
DB_FILE="${DATABASE_URL#sqlite:///}"
test -f "$DB_FILE" || { echo "Base introuvable : $DB_FILE (la créer d'abord à partir du schéma)" >&2; exit 1; }

# Garde DOCUMENT_STORAGE_DIR : présente et absolue
: "${DOCUMENT_STORAGE_DIR:?DOCUMENT_STORAGE_DIR manquante : refus de démarrer}"
case "$DOCUMENT_STORAGE_DIR" in
  /*) ;;
  *) echo "DOCUMENT_STORAGE_DIR doit être un chemin absolu" >&2; exit 1 ;;
esac

cd /srv/duoskills/app/backend   # à adapter : dossier backend/ sur le serveur

# La base doit contenir les 19 tables du schéma (ouverture en lecture seule : ne crée aucun fichier)
.venv/bin/python -c "import sqlite3,sys; c=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro', uri=True); n=c.execute('select count(*) from sqlite_master where type=? and name not like ?', ('table','sqlite_%')).fetchone()[0]; sys.exit(0 if n==19 else 'Schéma incomplet : %d tables au lieu de 19' % n)" "$DB_FILE"

exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers
```

HTTPS et proxy :

- A ne gère pas HTTPS lui-même et ne redirige pas HTTP vers HTTPS : c'est le rôle du proxy
  (Nginx, Caddy…) ou de l'hébergeur, placé devant A.
- **Proxy sur la même machine** : garder `--host 127.0.0.1`. A n'écoute alors que localement et n'est
  joignable de l'extérieur que par le proxy HTTPS. Avec `--host 0.0.0.0`, A serait aussi joignable
  directement en HTTP sur le port 8000.
- **Proxy sur une autre machine, ou hébergeur qui route vers un conteneur** : `--host 0.0.0.0` est alors
  nécessaire ; le port 8000 ne doit être accessible que depuis le proxy (pare-feu ou réseau privé).
- `--proxy-headers` fait lire à uvicorn les en-têtes `X-Forwarded-For` / `X-Forwarded-Proto`, mais par défaut
  uniquement s'ils viennent de `127.0.0.1`. Si le proxy est ailleurs, ajouter
  `--forwarded-allow-ips <adresse du proxy>` (ne pas mettre `*` si le port est joignable par d'autres).
  A n'utilise ni l'adresse IP du client ni d'URL absolue : ce réglage n'affecte que les journaux d'uvicorn.
- Un seul processus (`--workers 1`) : SQLite et le stockage local des documents ne sont pas prévus
  pour plusieurs serveurs.
- La documentation interactive `/docs` et `/openapi.json` reste publique : c'est le comportement de A.
  Si elle ne doit pas être visible, la bloquer au niveau du proxy.

### Données sensibles et Git

Ignorés par Git (vérifié) : `backend/.env`, `*.db`, `backend/storage/`, `frontend/.env*`
(sauf `.env.example`), `frontend/dist/`, `node_modules/`. Aucun de ces fichiers n'a jamais été commité.

## 3. Frontend

### Variables (définies dans l'hébergeur du frontend)

| Variable | Valeur de production |
|---|---|
| `VITE_USE_MOCK` | `false` |
| `VITE_API_URL` | URL HTTPS du backend, ex. `https://api.duoskills.exemple.fr` (sans `/` final) |

Toute variable `VITE_*` est copiée en clair dans le code envoyé au navigateur : aucun secret ne doit y figurer.
`vite.config.js` refuse de compiler si :

- `VITE_USE_MOCK=false` sans `VITE_API_URL` valide ;
- `VITE_API_URL` est en `http://` pour une compilation de production (sauf `localhost` / `127.0.0.1`) ;
- une variable `VITE_*` porte un nom de secret (`SECRET`, `PASSWORD`, `TOKEN`, `JWT`, `SIGNATURE`, `…_KEY`) ;
- `VITE_USE_MOCK` vaut autre chose que `true` ou `false`.

### Compilation et hébergement

```bash
cd frontend
npm ci
VITE_USE_MOCK=false VITE_API_URL=https://api.duoskills.exemple.fr npm run build
```

- Toutes les adresses renvoient `index.html` (application monopage) : `vercel.json` et `public/_redirects`.
- En-têtes de sécurité (`nosniff`, `Referrer-Policy`, `X-Frame-Options: DENY`, `Permissions-Policy`) :
  `vercel.json` et `public/_headers`.
- La session (jeton JWT) est gardée dans `sessionStorage` : elle survit au rafraîchissement de la page
  et disparaît à la fermeture de l'onglet.
- En mode réel, l'adresse `/v/{jeton}` (validation anonyme du prototype) affiche une page d'information :
  ce mécanisme n'existe pas dans A.

## 4. Vérifications après mise en ligne

Sur le serveur, vérifier d'abord que A utilise la bonne base (`/db-check` ne suffit pas) :

```bash
python3 -c "import sqlite3,sys; c=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro', uri=True); q=lambda t: c.execute('select count(*) from sqlite_master where type=? and name not like ?', (t,'sqlite_%')).fetchone()[0]; print(q('table'), 'tables,', q('trigger'), 'triggers')" "${DATABASE_URL#sqlite:///}"
# attendu : 19 tables, 36 triggers
test -e /srv/duoskills/app/backend/database/duoskills.db \
  && echo "ATTENTION : backend/database/duoskills.db existe sur le serveur (base de développement copiée ou base vide créée par défaut)" \
  || echo "OK : aucune base par défaut"
```

Puis depuis l'extérieur :

```bash
# L'API répond
curl -s https://api.duoskills.exemple.fr/
# Le frontend est autorisé par le CORS (réponse 200 avec access-control-allow-origin)
curl -si -X OPTIONS https://api.duoskills.exemple.fr/auth/login \
  -H "Origin: https://duoskills.exemple.fr" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type" | grep -i "^HTTP\|access-control-allow-origin"
# Une autre origine est refusée (400, sans access-control-allow-origin)
curl -si -X OPTIONS https://api.duoskills.exemple.fr/auth/login \
  -H "Origin: https://autre-site.exemple" -H "Access-Control-Request-Method: POST" | grep -i "^HTTP\|access-control-allow-origin"
```

Puis, dans le navigateur : inscription d'un élève et d'un recommandeur de test, demande de vérification,
document joint, décision, clôture et contrôle de la signature.

## 5. Ce que garantissent les documents et les signatures

Trois notions différentes, à ne pas confondre :

| Notion | Qui l'établit | Ce qu'elle garantit | Ce qu'elle ne garantit pas |
|---|---|---|---|
| **Intégrité du fichier** | Le serveur, automatiquement (empreinte SHA-256 calculée au dépôt, recalculée à chaque contrôle et à chaque vérification de signature) | Le fichier n'a pas été modifié depuis son dépôt. | Que son contenu soit vrai ni qu'il provienne de la personne indiquée. |
| **Authenticité (avis du recommandeur)** | Le recommandeur chargé de la vérification, par une déclaration enregistrée dans l'historique | Ce recommandeur déclare avoir jugé le document authentique, dans cette vérification. | Aucune vérification indépendante : DuoSkills ne contrôle ni le document à sa source, ni l'identité réelle du recommandeur. Le recommandeur peut aussi joindre et authentifier son propre document. |
| **Vérification indépendante** | Personne dans DuoSkills aujourd'hui | — | Elle n'existe pas : aucun organisme tiers ne confirme les documents ou les identités. |

La **signature numérique** (HMAC-SHA256, clé du serveur) prouve que le contenu signé (preuve,
expérience, compétences, empreintes des documents) n'a pas changé depuis la clôture de la vérification.
Elle ne prouve pas l'identité réelle du recommandeur : les comptes recommandeurs ne sont pas vérifiés
(limite H2 de `backend/DEVELOPMENT_NOTES.md`).

L'interface reprend ces distinctions : « Intégrité du fichier », « Avis du recommandeur »,
« Vérifiée par un recommandeur », et un avertissement d'identité à chaque endroit concerné.

## 6. Limites connues avant une mise en production réelle

- Comptes recommandeurs sans vérification d'identité (H2).
- Pas de révocation des jetons à la déconnexion ni au changement de mot de passe (M7) ; pas de limitation
  des tentatives de connexion (M8) : à compenser au niveau du proxy si possible.
- Le recommandeur ne connaît que l'identifiant de l'élève (A ne transmet ni nom ni e-mail).
- `/docs` public (voir plus haut).
- Dépendances du frontend : Vite 6.4.6 (`npm audit` : 0 vulnérabilité). Le serveur de développement n'est
  jamais utilisé en production : seuls les fichiers compilés sont publiés.
- Le chat, l'extraction et le CV sont simulés tant que le travail de C n'est pas livré (bandeau dans l'interface).
