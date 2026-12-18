# Contrat API : backend A

Ce document décrit l'API **réellement implémentée** par le backend A (`backend/app/`).
La référence exacte et à jour reste le schéma OpenAPI généré par A :

- documentation interactive : `http://127.0.0.1:8000/docs` (backend lancé en local) ;
- schéma brut : `GET /openapi.json`.

En cas de différence entre ce document et `/openapi.json`, c'est `/openapi.json` qui fait foi.

La proposition initiale de B (avant intégration avec A) est conservée en annexe : elle décrit encore le
format utilisé par le mode simulé (`VITE_USE_MOCK=true`), mais **ces routes n'existent pas dans A**.

## 1. Conventions générales

| Sujet | Règle |
|---|---|
| Format | JSON (`Content-Type: application/json`), sauf le dépôt de document (`multipart/form-data`) et le téléchargement (fichier brut). |
| Identifiants | Entiers. Élèves et recommandeurs sont dans **deux tables distinctes** : un élève n°1 et un recommandeur n°1 peuvent coexister. Le rôle fait partie de l'identité. |
| Dates | Chaînes ISO 8601 UTC, ex. `2026-12-14T10:00:00.123Z`. Les dates d'expérience sont au format `AAAA-MM-JJ`. |
| Champs en entrée | Les corps JSON refusent tout champ inconnu (`extra="forbid"`) : réponse 422. |
| E-mails | Mis en minuscules et sans espaces avant enregistrement ; format vérifié (422 si invalide). |
| Pagination | `?limit=` (défaut 20) et `?offset=` (défaut 0). Les valeurs hors bornes sont **ramenées** dans l'intervalle (`limit` entre 1 et 100, `offset` ≥ 0) ; une valeur non entière donne 422. Réponse : `{"items": [...], "total", "limit", "offset"}`. |
| Valeurs nulles | Les champs optionnels absents sont renvoyés à `null`. |

### Erreurs

Toutes les erreurs ont la forme `{"detail": ...}` :

- `detail` est une **chaîne** pour les erreurs métier (400, 401, 403, 404, 409, 413) ;
- `detail` est une **liste** d'objets `{type, loc, msg, input}` pour les erreurs de validation (422).

| Code | Signification dans A |
|---|---|
| 200 / 201 / 204 | Succès (204 : aucun corps). |
| 400 | Requête incohérente (doublons dans une liste, type de fichier refusé, contenu ne correspondant pas à l'extension…). |
| 401 | Pas de jeton, jeton invalide ou expiré, compte supprimé (`"Not authenticated or invalid token"`), ou identifiants de connexion incorrects (`"Invalid credentials"`). |
| 403 | Mauvais rôle pour cette route, ou action réservée à une autre personne de la vérification. |
| 404 | Ressource inexistante **ou appartenant à quelqu'un d'autre** : A ne révèle pas l'existence des données d'autrui. |
| 409 | Conflit avec l'état actuel : doublon, élément verrouillé, vérification déjà close, règle métier non respectée. |
| 413 | Fichier trop volumineux (défaut 10 Mo, `MAX_UPLOAD_SIZE_BYTES`). |
| 422 | Corps ou paramètre invalide (champ manquant, champ inconnu, type, longueur, valeur hors liste). |

## 2. Authentification

1. Créer un compte : `POST /auth/register/student` ou `POST /auth/register/recommender`.
2. Se connecter : `POST /auth/login` avec le rôle choisi. La réponse contient un jeton JWT.
3. Envoyer le jeton sur toutes les autres routes : `Authorization: Bearer <access_token>`.

- Jeton JWT signé HS256 par le serveur, valable `expires_in` secondes (défaut 3600 s, `ACCESS_TOKEN_EXPIRE_MINUTES`).
- Pas de cookie, pas de route de rafraîchissement ni de déconnexion côté serveur : se déconnecter consiste
  à oublier le jeton ; il reste valide jusqu'à son expiration.
- Un même e-mail peut avoir un compte élève **et** un compte recommandeur (deux comptes distincts) ;
  `role` choisit lequel utiliser à la connexion.
- Le compte est relu à chaque requête : un compte supprimé est refusé immédiatement (401).
- Routes publiques (sans jeton) : `POST /auth/register/*`, `POST /auth/login`, `GET /`, `GET /db-check`,
  `/docs`, `/openapi.json`.

### Rôles

Dans les tableaux ci-dessous, la colonne **Rôle** indique :

- **élève** : réservé aux comptes élève (sinon 403) ;
- **recommandeur** : réservé aux comptes recommandeur (sinon 403) ;
- **connecté** : tout compte connecté, avec un contrôle d'accès sur la ressource (404 si elle n'est pas visible).

La colonne **Front** indique si le frontend appelle déjà la route en mode réel (`src/api/http.js`).

## 3. Comptes

| Méthode | Route | Rôle | Corps / paramètres | Réponse | Front |
|---|---|---|---|---|---|
| POST | `/auth/register/student` | public | `{name, email, password}` | 201 `AccountOut` | oui |
| POST | `/auth/register/recommender` | public | `{name, email, password}` | 201 `AccountOut` | oui |
| POST | `/auth/login` | public | `{email, password, role}` | 200 `TokenOut` | oui |
| GET | `/accounts/me` | connecté | | 200 `AccountOut` | oui |
| PATCH | `/accounts/me` | connecté | `{name}` | 200 `AccountOut` | non |
| POST | `/accounts/me/password` | connecté | `{current_password, new_password}` | 204 | non |
| DELETE | `/accounts/me` | connecté | | 204 (compte anonymisé, vérifications DRAFT annulées) | non |
| GET | `/recommenders/lookup?email=` | élève | `email` (requis) | 200 `{recommender_id, name}` ; 404 si inconnu | oui |

- `name` : 1 à 120 caractères. `password` / `new_password` : 8 à 128 caractères.
- `role` : `student` ou `recommender`.
- Inscription avec un e-mail déjà utilisé pour ce rôle : 409.

```json
// AccountOut
{ "id": 1, "role": "student", "name": "Ana", "email": "ana@exemple.fr", "status": "ACTIVE" }

// TokenOut
{ "access_token": "eyJ...", "token_type": "bearer", "expires_in": 3600, "role": "student" }
```

## 4. Compétences et score de confiance

| Méthode | Route | Rôle | Corps / paramètres | Réponse | Front |
|---|---|---|---|---|---|
| GET | `/skills` | connecté | `search`, `category`, `limit`, `offset` | 200 page de `SkillOut` | oui |
| POST | `/skills` | connecté | `{name, description?, category?}` | 201 `SkillOut` ; 409 si le nom existe déjà | oui |
| GET | `/skills/{skill_id}` | connecté | | 200 `SkillOut` | oui |
| GET | `/students/me/skills` | élève | | 200 liste de `StudentSkillOut` (non paginée) | oui |
| POST | `/students/me/skills` | élève | `{skill_id, level}` | 201 `StudentSkillOut` | oui |
| GET | `/students/me/skills/{skill_id}` | élève | | 200 `StudentSkillOut` | non |
| PATCH | `/students/me/skills/{skill_id}` | élève | `{level}` | 200 `StudentSkillOut` | non |
| DELETE | `/students/me/skills/{skill_id}` | élève | | 204 | non |
| GET | `/students/me/skills/{skill_id}/trust` | élève | | 200 `TrustBreakdown` | non |

- Le catalogue est commun et monolingue : tout compte connecté peut **ajouter** une compétence, personne ne
  peut la modifier ni la supprimer. `name` : 1 à 120 caractères ; `category` : 1 à 80 ; `description` : 2000 max.
- `level` : `BEGINNER`, `INTERMEDIATE`, `ADVANCED` ou `EXPERT`. C'est un niveau **déclaré** : il n'entre pas
  dans le score de confiance.

```json
// StudentSkillOut
{
  "skill": { "skill_id": 3, "name": "Teamwork", "description": null, "category": null },
  "level": "INTERMEDIATE",
  "trust": {
    "verified_evidence_count": 1,
    "verifying_recommender_count": 1,
    "verified_evidence_points": 25,
    "endorsing_recommender_count": 0,
    "endorsement_points": 0,
    "self_declared_evidence_count": 1,
    "self_declared_points": 5,
    "pending_evidence_count": 0,
    "rejected_evidence_count": 0,
    "confidence_score": 30,
    "verified_by": [{ "recommender_id": 2, "name": "Mme Diallo", "email": "diallo@exemple.fr", "identity_verified": false }],
    "endorsed_by": [],
    "explanation": "...",
    "identity_disclaimer": "..."
  }
}
```

**Score de confiance (`confidence_score`, de 0 à 100)**, recalculé à chaque requête, jamais stocké.
Pour un élève et une compétence, à partir des expériences de l'élève liées à cette compétence :

| Composante | Ce qui est compté | Points | Plafond |
|---|---|---|---|
| Vérification | recommandeurs **distincts** ayant accepté (et signé) une preuve dans une vérification COMPLETED | 25 chacun | 50 |
| Recommandations | recommandeurs **distincts** ayant une recommandation FINALIZED et signée qui cite la compétence | 20 chacun | 40 |
| Preuves déclaratives | preuves ni vérifiées ni rejetées (y compris celles en cours de vérification) | 5 chacune | 10 |

`identity_verified` vaut toujours `false` : les comptes recommandeurs ne sont pas vérifiés. Le score indique
qu'un compte DuoSkills s'est porté garant, pas qui est cette personne dans la réalité.

## 5. Expériences et preuves

| Méthode | Route | Rôle | Corps / paramètres | Réponse | Front |
|---|---|---|---|---|---|
| GET | `/experiences` | élève | `limit`, `offset` | 200 page de `ExperienceOut` | oui |
| POST | `/experiences` | élève | `{title, description?, start_date?, end_date?}` | 201 `ExperienceOut` | oui |
| GET | `/experiences/{experience_id}` | connecté | | 200 `ExperienceOut` (élève propriétaire ou recommandeur invité) | oui |
| PATCH | `/experiences/{experience_id}` | élève | mêmes champs, tous optionnels | 200 `ExperienceOut` ; 409 si verrouillée | non |
| DELETE | `/experiences/{experience_id}` | élève | | 204 ; 409 si elle a des preuves ou des recommandations | non |
| POST | `/experiences/{experience_id}/skills` | élève | `{skill_id}` | 201 `ExperienceOut` ; 409 si verrouillée | oui |
| DELETE | `/experiences/{experience_id}/skills/{skill_id}` | élève | | 204 ; 409 si verrouillée | oui |
| GET | `/evidences` | élève | `experience_id?`, `limit`, `offset` | 200 page de `EvidenceOut` | oui |
| POST | `/evidences` | élève | `{experience_id, evidence_type, description?}` | 201 `EvidenceOut` | oui |
| GET | `/evidences/{evidence_id}` | connecté | | 200 `EvidenceOut` | oui |
| PATCH | `/evidences/{evidence_id}` | élève | `{evidence_type?, description?}` | 200 `EvidenceOut` ; 409 si verrouillée | non |
| DELETE | `/evidences/{evidence_id}` | élève | | 204 ; 409 si verrouillée | non |

- `title` : 1 à 200 caractères ; `description` : 5000 max ; `end_date` doit être ≥ `start_date` (sinon 422).
- `evidence_type` : `DOCUMENTARY`, `DIGITAL_LINK`, `PHYSICAL_ARTIFACT`, `THIRD_PARTY_CONFIRMATION` ou `OTHER`.
- **Verrouillage** : une preuve soumise à une vérification ne peut plus être modifiée ni supprimée ; son
  expérience ne peut plus être modifiée et ses compétences ne peuvent plus être ajoutées ni retirées.

```json
// ExperienceOut
{ "experience_id": 5, "student_id": 1, "title": "Club de robotique", "description": null,
  "start_date": "2025-09-01", "end_date": null, "skill_ids": [3, 7] }

// EvidenceOut
{ "evidence_id": 9, "experience_id": 5, "created_by_student_id": 1, "evidence_type": "DOCUMENTARY",
  "description": "Attestation du club", "created_at": "2026-12-14T10:00:00.123Z",
  "verification_status": "PENDING", "is_locked": true }
```

`verification_status` est calculé : `NOT_SUBMITTED` → `PENDING` (dans une vérification DRAFT) →
`VERIFIED` (acceptée dans une vérification COMPLETED) ou `REJECTED`.

## 6. Vérifications

| Méthode | Route | Rôle | Corps / paramètres | Réponse | Front |
|---|---|---|---|---|---|
| GET | `/verifications` | connecté | `status?` (`DRAFT`, `COMPLETED`, `CANCELLED`), `limit`, `offset` | 200 page de `VerificationOut` (élève : ses demandes ; recommandeur : celles qui lui sont assignées) | oui |
| POST | `/verifications` | élève | `{recommender_id, evidence_ids}` | 201 `VerificationOut` (statut DRAFT) | oui |
| GET | `/verifications/{verification_id}` | connecté | | 200 `VerificationOut` | oui |
| POST | `/verifications/{verification_id}/evidences` | élève | `{evidence_id}` | 201 `VerificationOut` | oui |
| DELETE | `/verifications/{verification_id}/evidences/{evidence_id}` | élève | | **200** `VerificationOut` | oui |
| POST | `/verifications/{verification_id}/evidences/{evidence_id}/decision` | recommandeur assigné | `{result, decision_comment?}` | 200 `VerificationOut` | oui |
| GET | `/verifications/{verification_id}/justifications` | connecté | | 200 liste de `JustificationOut` | oui |
| POST | `/verifications/{verification_id}/justifications` | connecté (élève ou recommandeur de la vérification) | `{description, justification_type, evidence_ids, document_ids}` | 201 `JustificationOut` | oui |
| POST | `/verifications/{verification_id}/complete` | recommandeur assigné | | 200 `VerificationOut` (COMPLETED) ; 409 avec la liste des conditions manquantes | oui |
| POST | `/verifications/{verification_id}/cancel` | élève ou recommandeur de la vérification | `{reason}` | 200 `VerificationOut` (CANCELLED) | oui |
| GET | `/verifications/{verification_id}/history` | connecté | | 200 liste de `HistoryOut` | oui |
| GET | `/verifications/{verification_id}/signatures` | connecté | | 200 liste de `SignatureOut` | oui |

Règles :

- Une vérification a au moins une preuve, toutes du même élève. Doublons dans `evidence_ids` : 400.
  Un élève ne peut pas se choisir lui-même comme recommandeur (même e-mail) : 409.
- Toutes les modifications ne sont possibles qu'en DRAFT ; après COMPLETED ou CANCELLED : 409.
- Retirer une preuve : impossible si une décision finale existe, si c'est la dernière preuve, ou si une
  justification la cite (409).
- `result` : `ACCEPTED`, `REJECTED` (commentaire obligatoire, sinon 422) ou `NEEDS_INFO`. Une décision peut être
  changée tant que la vérification est DRAFT ; chaque changement est inscrit dans l'historique.
- `justification_type` : `EXPLANATION`, `CORROBORATION`, `CONTEXT` ou `OTHER`. `evidence_ids` doivent appartenir
  à la vérification (400 sinon) ; `document_ids` doivent être des documents **déposés par l'auteur** de la
  justification (404 sinon).
- **Clôture** : chaque preuve doit avoir une décision finale (ACCEPTED ou REJECTED) et être soutenue par une
  justification contenant au moins un document intact (empreinte SHA-256 recontrôlée) que **le recommandeur de
  cette vérification** a déclaré `AUTHENTIC` **dans cette vérification**. Chaque preuve acceptée est alors signée.
- L'historique et les signatures ne peuvent être ni modifiés ni supprimés.
- Le recommandeur ne voit de l'élève que son identifiant (`submitted_by_student_id`), ni nom ni e-mail.

```json
// VerificationOut
{
  "verification_id": 4, "recommender_id": 2,
  "recommender": { "recommender_id": 2, "name": "Mme Diallo", "email": "diallo@exemple.fr", "identity_verified": false },
  "status": "DRAFT", "created_at": "2026-12-14T10:00:00.123Z", "completed_at": null,
  "evidences": [
    { "evidence_id": 9, "submitted_by_student_id": 1, "result": "PENDING", "decision_comment": null,
      "submitted_at": "2026-12-14T10:00:00.123Z", "decided_at": null }
  ]
}

// JustificationOut
{ "justification_id": 3, "description": "Attestation signée du club", "justification_type": "CORROBORATION",
  "created_at": "...", "creator_student_id": 1, "creator_recommender_id": null,
  "evidence_ids": [9], "document_ids": [6] }

// HistoryOut
{ "history_id": 12, "verification_id": 4, "actor_student_id": null, "actor_recommender_id": 2,
  "event_type": "DECISION_RECORDED", "description": "Evidence #9: ACCEPTED", "created_at": "..." }
```

## 7. Documents

| Méthode | Route | Rôle | Corps / paramètres | Réponse | Front |
|---|---|---|---|---|---|
| POST | `/documents` | connecté | multipart : `file`, `document_type` | 201 `DocumentOut` | oui |
| GET | `/documents/{document_id}` | connecté | | 200 `DocumentOut` | oui |
| GET | `/documents/{document_id}/download` | connecté | | 200 fichier brut, en-tête `X-Content-SHA256` | oui |
| POST | `/documents/{document_id}/integrity-check` | connecté | | 200 `IntegrityCheckOut` | oui |
| PATCH | `/documents/{document_id}/authenticity` | recommandeur | `{authenticity_status}` | 200 `DocumentOut` | oui |
| DELETE | `/documents/{document_id}` | connecté (déposant) | | 204 ; 409 si le document est utilisé | oui |

- Types acceptés : `.pdf`, `.png`, `.jpg`, `.jpeg`, `.txt`. Le contenu est contrôlé (signature binaire du
  format, ou UTF-8 valide pour `.txt`) : un fichier dont le contenu ne correspond pas à l'extension est refusé (400).
- `document_type` : texte libre de 1 à 50 caractères (ex. `CERTIFICATE`, `ATTESTATION`, `PHOTO`).
- Le serveur calcule l'empreinte SHA-256 au dépôt (`file_hash`) et stocke le fichier sous un nom aléatoire.
- Visibilité : le déposant, les participants d'une vérification qui utilise le document, et l'auteur ou
  l'élève d'une recommandation finalisée qui le cite.
- `integrity_status` : `VALID` au dépôt, recalculé par `integrity-check`.
- `authenticity_status` : `PENDING` au dépôt ; `AUTHENTIC`, `NOT_AUTHENTICATED` ou `REJECTED` est une
  **déclaration du recommandeur** de la vérification, pas une vérification indépendante.

```json
// DocumentOut
{ "document_id": 6, "document_type": "CERTIFICATE", "file_name": "attestation.pdf",
  "file_hash": "2cb4b143...", "integrity_status": "VALID", "authenticity_status": "PENDING",
  "uploaded_at": "...", "uploaded_by_student_id": 1, "uploaded_by_recommender_id": null }

// IntegrityCheckOut
{ "document_id": 6, "stored_hash": "2cb4...", "computed_hash": "2cb4...", "file_present": true,
  "matches": true, "integrity_status": "VALID" }
```

## 8. Recommandations (pas encore utilisées par le frontend)

| Méthode | Route | Rôle | Corps / paramètres | Réponse |
|---|---|---|---|---|
| GET | `/recommendations` | connecté | `experience_id?`, `status?` (`DRAFT`, `FINALIZED`), `limit`, `offset` | 200 page de `RecommendationOut` |
| POST | `/recommendations` | recommandeur | `{experience_id, content, skill_ids}` | 201 `RecommendationOut` |
| GET | `/recommendations/{recommendation_id}` | connecté | | 200 `RecommendationOut` |
| PATCH | `/recommendations/{recommendation_id}` | recommandeur (auteur) | `{content?, skill_ids?}` | 200 ; 409 si FINALIZED |
| DELETE | `/recommendations/{recommendation_id}` | recommandeur (auteur) | | 204 ; 409 si FINALIZED |
| POST | `/recommendations/{recommendation_id}/documents` | recommandeur (auteur) | `{document_id}` | 201 `RecommendationOut` |
| POST | `/recommendations/{recommendation_id}/finalize` | recommandeur (auteur) | | 200 `RecommendationOut` (FINALIZED, signée) |

- Un recommandeur ne peut recommander qu'une expérience qu'il a été invité à vérifier.
- Les compétences citées doivent être liées à l'expérience ; la finalisation exige au moins une compétence.
- Une recommandation FINALIZED est signée, non modifiable et non supprimable. L'élève ne la voit qu'une fois finalisée.

## 9. Signatures

| Méthode | Route | Rôle | Réponse | Front |
|---|---|---|---|---|
| GET | `/signatures/{signature_id}` | connecté | 200 `SignatureOut` | non |
| GET | `/signatures/{signature_id}/verify` | connecté | 200 `SignatureCheckOut` | oui |

La signature est un HMAC-SHA256 calculé par le serveur sur le contenu signé (preuve, expérience,
compétences liées, empreintes des documents). La vérification recalcule ce contenu et réempreinte les fichiers :
toute modification donne `valid: false` (jamais une erreur 500).

`SignatureOut` est renvoyé par `GET /signatures/{signature_id}`, par `GET /verifications/{id}/signatures`
(une signature par preuve acceptée) et dans le champ `signature` d'une recommandation finalisée.

| Champ | Type | Signification |
|---|---|---|
| `signature_id` | entier | Identifiant de la signature. |
| `recommender_id` | entier | Recommandeur signataire. |
| `recommendation_id` | entier ou `null` | Recommandation signée ; `null` pour une preuve. |
| `verification_id`, `evidence_id` | entier ou `null` | Vérification et preuve signées ; `null` pour une recommandation. |
| `algorithm` | texte | Toujours `HMAC-SHA256`. |
| `signature_value` | texte (64 caractères hexadécimaux) | HMAC calculé par le serveur. |
| `signed_content_hash` | texte (SHA-256, 64 caractères hexadécimaux) | Empreinte du contenu signé au moment de la signature. |
| `signed_content_reference` | texte ou `null` | Objet signé : `verification:{id}/evidence:{id}` ou `recommendation:{id}`. |
| `certificate_reference` | texte ou `null` | Identifiant de la clé du serveur (`SIGNATURE_KEY_ID`, défaut `server-hmac-v1`). |
| `verification_status` | `PENDING`, `VALID` ou `INVALID` | Statut **enregistré à la signature** (`VALID`). Il n'est pas recalculé : l'état réel se contrôle avec `/verify`. |
| `signed_at` | date ISO 8601 | Date de la signature. |
| `signer` | objet | Identité du compte signataire : `{recommender_id, name, email, identity_verified}` ; `identity_verified` vaut toujours `false`. |

Exemple obtenu sur une base de test :

```json
// SignatureOut
{
  "signature_id": 1,
  "recommender_id": 1,
  "recommendation_id": null,
  "verification_id": 1,
  "evidence_id": 1,
  "algorithm": "HMAC-SHA256",
  "signature_value": "2e61ae7157550fe7695cab3f1b18b63ad178524c09e6224f0f1edf3c9b12c18b",
  "signed_content_hash": "3218ec8923d20b2386b4b97177db12a6379b989566098de85148d377f3df47d6",
  "signed_content_reference": "verification:1/evidence:1",
  "certificate_reference": "server-hmac-v1",
  "verification_status": "VALID",
  "signed_at": "2026-12-18T13:00:06.570Z",
  "signer": { "recommender_id": 1, "name": "Mme Diallo", "email": "diallo@example.com", "identity_verified": false }
}

// SignatureCheckOut (GET /signatures/1/verify)
{
  "signature_id": 1,
  "valid": true,
  "content_hash_matches": true,
  "signature_matches": true,
  "files_intact": true,
  "current_content_hash": "3218ec8923d20b2386b4b97177db12a6379b989566098de85148d377f3df47d6",
  "detail": "Signature is valid: signed content and files are unchanged",
  "identity_disclaimer": "The signer is identified by the name and email of a DuoSkills recommender account. This identity is NOT verified against a real-world identity."
}
```

Une signature valide prouve que le contenu n'a pas changé depuis la clôture ; elle ne prouve pas l'identité
réelle du recommandeur.

## 10. Santé

| Méthode | Route | Rôle | Réponse |
|---|---|---|---|
| GET | `/` | public | `{"message", "status": "running"}` |
| GET | `/db-check` | public | `{"message", "result": 1}` : la connexion fonctionne, mais cela ne prouve pas que la base contient le schéma (voir `DEPLOIEMENT.md`). |

## 11. Hors de A : fonctionnalités de C

Le chat (`/chat`), l'extraction (`/extract`) et la génération de CV (`/generate-cv`) prévus dans la
proposition de B **n'existent pas dans A**. En mode réel, le frontend les garde simulés, avec un bandeau
qui le signale, jusqu'à la livraison du travail de C. La validation anonyme par lien (`/validation-link`,
`/validation/{token}`, page `/v/{token}`) n'existe pas non plus : dans A, seule une vérification par un
compte recommandeur connecté est possible.

---

## Annexe : proposition initiale de B (prototype, mode simulé)

Texte d'origine conservé tel quel. Il décrit le format utilisé par `src/api/mock.js` et
`src/api/prototypeHttp.js`. Ces routes, le `session_id` et le score sur 5 **ne correspondent pas** au backend A.

### Contrat API : proposition de B (à valider avec A et C)

Tout ce que le front appelle. Si A ou C changent un nom de champ, ils le disent ici avant de coder.
Le front utilise `session_id` (UUID généré côté navigateur), pas de compte. `lang` vaut `fr` ou `en`.

#### Format JSON d'une compétence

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

#### Endpoints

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

#### Côté front

- `VITE_USE_MOCK=true` (défaut) : tout marche sans backend, avec une API simulée dans `src/api/mock.js`.
- `VITE_USE_MOCK=false` et `VITE_API_URL=...` : appelle le vrai backend (`src/api/http.js`).
- La page publique de validation est servie sur `/v/{token}`.
- Le simulateur garde les données dans le navigateur : il ne marche pas entre deux téléphones. Pour tester avec un vrai proche, il faut le vrai backend.
