# DuoSkills — Backend

FastAPI + SQLAlchemy + SQLite API for DuoSkills: students document skills
gained outside school (sport, volunteering, projects...), attach evidence, and
get it **verified** by a recommender. Verified evidence and finalized
recommendations are **digitally signed**, and every verification step is kept
in an **append-only history**.

- Decisions and their reasons: [DEVELOPMENT_NOTES.md](DEVELOPMENT_NOTES.md)
- What to study next: [LEARNING_BACKLOG.md](LEARNING_BACKLOG.md)

---

## 1. Installation (Ubuntu)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt    # runtime + test dependencies
# (production only needs: pip install -r requirements.txt)
```

## 2. Environment configuration

```bash
cp .env.exemple .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # run twice
```

Put the two generated values in `.env`:

| Variable | Required | Meaning |
|---|---|---|
| `JWT_SECRET_KEY` | yes | Signs login tokens. ≥ 32 chars. |
| `SIGNATURE_SECRET_KEY` | yes | Signs recommendations and verified evidence. ≥ 32 chars, different from the JWT key. **Changing it makes existing signatures unverifiable.** |
| `SIGNATURE_KEY_ID` | no | Label stored with each signature (default `server-hmac-v1`). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | Token lifetime (default 60). |
| `DATABASE_URL` | no (local) / **yes (production)** | SQLAlchemy URL of the database. Use an **absolute** path: `sqlite:////absolute/path/duoskills.db` (a relative path depends on the folder uvicorn is started from). If unset, the app silently uses `backend/database/duoskills.db`, the development database; if that file does not exist, SQLite creates an empty one: the app starts and `/db-check` answers 200, but every request that reads or writes data fails with 500. An empty value (`DATABASE_URL=`) prevents startup. Production setup: [frontend/docs/DEPLOIEMENT.md](../frontend/docs/DEPLOIEMENT.md). |
| `DOCUMENT_STORAGE_DIR` | no | Where uploaded files go (default `backend/storage/documents`). |
| `MAX_UPLOAD_SIZE_BYTES` | no | Default 10 MB. |
| `CORS_ALLOWED_ORIGINS` | no | Frontend origins allowed to call the API, comma-separated, exact (e.g. `http://localhost:5173`). `*` is refused. Empty = no cross-origin access. |

The app **refuses to start** if a required secret (`JWT_SECRET_KEY`,
`SIGNATURE_SECRET_KEY`) is missing or shorter than 32 characters. The values in
`.env.exemple` are deliberately too short, so a copied file cannot start the API
until both secrets are replaced. `.env` and `storage/` are git-ignored: never commit them.

## 3. Database setup

The schema (19 tables + 36 integrity triggers) lives in
`database/duoskills_schema.sql`. **Always create the database from this file**,
never with SQLAlchemy's `create_all()` (that would skip the triggers).

```bash
# Only if database/duoskills.db does not exist yet:
sqlite3 database/duoskills.db < database/duoskills_schema.sql
```

Foreign keys are enabled on every connection by `app/core/database.py`.

## 4. Start the API

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload
```

- Interactive docs: http://127.0.0.1:8000/docs
- Health: `GET /` and `GET /db-check`

## 5. Run the tests

```bash
cd backend
source .venv/bin/activate
pytest            # or: pytest -v,  pytest tests/test_workflow.py
```

Each test builds a **new temporary database** from `duoskills_schema.sql`
and a temporary upload folder. The development database is never touched.
The older SQL-level tests are still available:
`sqlite3 /tmp/t.db < database/duoskills_schema.sql && sqlite3 /tmp/t.db < database/duoskills_tests.sql`.

---

## 6. Authentication

There are two kinds of accounts, stored in two tables: **student** and
**recommender**.

1. `POST /auth/register/student` or `/auth/register/recommender` with
   `{"name", "email", "password"}` (password ≥ 8 chars).
2. `POST /auth/login` with `{"email", "password", "role": "student"|"recommender"}`.
   The response contains an `access_token` (JWT, expires after 60 min).
3. Send `Authorization: Bearer <token>` on every other request. In `/docs`,
   click **Authorize** and paste the token.

- Passwords are hashed with **Argon2id** (never stored in clear).
- Login errors are identical for "unknown email" and "wrong password".
- The account is re-checked on each request: a deleted account is locked out
  immediately.
- `DELETE /accounts/me` **anonymizes** the account (name, email and password
  erased) instead of deleting the row, so the audit trail stays valid.

### Authorization rules (summary)

| Resource | Who can read | Who can change |
|---|---|---|
| Experience, Evidence | owner student; recommender invited to verify it | owner student |
| Verification | owner student, assigned recommender | see workflow below |
| Document | uploader; participants of a verification using it; recommendation author / student once finalized | uploader (delete), assigned recommender (authenticity) |
| Recommendation | author; the student once FINALIZED | author, DRAFT only |
| Skill catalog | any logged-in user | any logged-in user can **add** (no edit/delete) |

Records you may not see answer **404** (not 403), so the API never reveals
that another user's record exists.

## 7. API endpoints

Full contract (methods, roles, request and response fields, error codes):
[frontend/docs/API_CONTRAT.md](../frontend/docs/API_CONTRAT.md). The generated OpenAPI
schema (`/docs`, `/openapi.json`) remains the reference.

| Area | Endpoints |
|---|---|
| Auth & account | `POST /auth/register/student`, `POST /auth/register/recommender`, `POST /auth/login`, `GET/PATCH/DELETE /accounts/me`, `POST /accounts/me/password`, `GET /recommenders/lookup?email=` |
| Skills | `GET/POST /skills`, `GET /skills/{id}` |
| My skills | `GET/POST /students/me/skills`, `GET/PATCH/DELETE /students/me/skills/{skill_id}`, `GET /students/me/skills/{skill_id}/trust` |
| Experiences | `GET/POST /experiences`, `GET/PATCH/DELETE /experiences/{id}`, `POST /experiences/{id}/skills`, `DELETE /experiences/{id}/skills/{skill_id}` |
| Evidence | `GET/POST /evidences`, `GET/PATCH/DELETE /evidences/{id}` |
| Verifications | `GET/POST /verifications`, `GET /verifications/{id}`, `POST /verifications/{id}/evidences`, `DELETE /verifications/{id}/evidences/{evidence_id}`, `POST /verifications/{id}/evidences/{evidence_id}/decision`, `GET/POST /verifications/{id}/justifications`, `POST /verifications/{id}/complete`, `POST /verifications/{id}/cancel`, `GET /verifications/{id}/history`, `GET /verifications/{id}/signatures` |
| Documents | `POST /documents` (multipart: `file`, `document_type`), `GET/DELETE /documents/{id}`, `GET /documents/{id}/download`, `POST /documents/{id}/integrity-check`, `PATCH /documents/{id}/authenticity` |
| Recommendations | `GET/POST /recommendations`, `GET/PATCH/DELETE /recommendations/{id}`, `POST /recommendations/{id}/documents`, `POST /recommendations/{id}/finalize` |
| Signatures | `GET /signatures/{id}`, `GET /signatures/{id}/verify` |

Lists are paginated with `?limit=` (1–100, default 20) and `?offset=`, and
return `{"items", "total", "limit", "offset"}`. Some lists accept filters
(`status`, `experience_id`, `search`, `category`).

**Status codes**: 200/201/204 success · 400 invalid request (business) ·
401 not authenticated · 403 wrong role or not allowed for that action ·
404 not found *or not yours* · 409 conflict with current state (duplicate,
locked record, rule violated) · 413 file too large · 422 validation error.
Errors always look like `{"detail": ...}`: `detail` is a **string** for business errors
(400, 401, 403, 404, 409, 413) and a **list** of `{type, loc, msg, input}` objects for
validation errors (422), one entry per invalid field.

## 8. Verification workflow (how evidence gets verified)

```
Student                                     Recommender
-------                                     -----------
POST /experiences (+ /skills)
POST /evidences
GET  /recommenders/lookup?email=...
POST /verifications {recommender_id, evidence_ids}   --> status DRAFT, evidence LOCKED
POST /documents  (upload proof, server hashes it)
POST /verifications/{id}/justifications
     {description, type, evidence_ids, document_ids}
                                            PATCH /documents/{id}/authenticity  AUTHENTIC
                                            POST  .../evidences/{eid}/decision  ACCEPTED|REJECTED|NEEDS_INFO
                                            POST  /verifications/{id}/complete
                                              -> COMPLETED, each ACCEPTED evidence signed
GET /verifications/{id}/history, /signatures, /signatures/{sid}/verify
```

A verification can only be **completed** when:
1. it is still DRAFT,
2. every evidence has a final decision (ACCEPTED or REJECTED; REJECTED needs a comment),
3. every evidence is supported by a justification with at least one document
   that **this verification's recommender** marked AUTHENTIC **in this
   verification** (an authentication from another verification does not
   count), and whose file still matches its **SHA-256** (re-checked at
   completion time).

After COMPLETED or CANCELLED, nothing about the verification can change.

Evidence `verification_status` (computed): `NOT_SUBMITTED` → `PENDING` (in
a draft verification) → `VERIFIED` (accepted in a completed one) or `REJECTED`.

## 9. Confidence score

`GET /students/me/skills` and `/students/me/skills/{id}/trust` return a
score **from 0 to 100** with its full breakdown. It is recomputed on every
request and never stored.

For one student and one skill, using the student's experiences linked to that skill:

| Component | Counted | Points | Max |
|---|---|---|---|
| Verification | **distinct recommenders** who ACCEPTED (and signed) evidence in a COMPLETED verification | 25 each | 50 |
| Endorsements | **distinct recommenders** with a FINALIZED, signed recommendation naming the skill | 20 each | 40 |
| Self-declared evidence | evidence not verified (and not rejected) | 5 each | 10 |

Why: independent third-party verification is worth much more than a
self-declaration. Counting *distinct* recommenders means one person can add
at most 25 + 20 = 45 points, however many items they verify.

The response lists **who** verified and endorsed (`verified_by`,
`endorsed_by`: name, email, `identity_verified: false`).

> **Identity limitation:** recommender accounts are not identity-verified.
> A score or a valid signature proves that a DuoSkills account vouched, **not**
> who that person is in real life. A student controlling a second recommender
> account can still reach 45 points. Always look at `verified_by`.

The self-declared `level` (BEGINNER → EXPERT) is **not** used: confidence
measures credibility, not proficiency.

## 10. Important business rules (enforced server-side)

- **Evidence** belongs to one of the student's experiences (composite FK).
  Once submitted to a verification it cannot be edited or deleted.
- **Experience** cannot be edited once its evidence was submitted or a
  recommendation about it was finalized; cannot be deleted while it has
  evidence or recommendations.
- **Verification** always has ≥ 1 evidence, all from the same student; a
  student cannot choose a recommender account with their own email.
- **Recommendation**: a recommender may only recommend an experience they were
  invited to verify; endorsed skills must be linked to the experience;
  finalization needs ≥ 1 skill; FINALIZED = signed, immutable, undeletable.
- **Documents**: hash computed by the server; type checked by content (magic
  bytes); stored under a random name; cannot be deleted while used.
- **History** and **signatures**: append-only (no API to modify them, and
  database triggers block UPDATE/DELETE).
- **Signatures** can be re-verified at any time: the signed content (including
  the experience's skills) is rebuilt from current data and every signed file
  is re-hashed, so tampering in the database or on disk is detected
  (`valid: false`, never a server error).
- **Experience skills** cannot be linked or unlinked once the experience is
  locked.
- **Account deletion** cancels the account's DRAFT verifications (with a
  history entry) in the same transaction.

## 11. Database architecture

```
Student ─┬─< StudentSkill >── Skill ──< ExperienceSkill >─┐
         └─< Experience ─────────────────────────────────┘
               ├─< Evidence ─< VerificationEvidence >── Verification >── Recommender
               │                    │                       ├─< VerificationJustification >── Justification ─< JustificationDocument >── Document
               │                    └─< VerificationEvidenceJustification (links both)
               │                    └─< DigitalSignature (evidence)
               └─< Recommendation >── Recommender
                      ├─< RecommendationSkill >── Skill
                      ├─< RecommendationDocument >── Document
                      └─< DigitalSignature (recommendation)
Verification ─< VerificationHistory (append-only)
```

All foreign keys are `ON DELETE RESTRICT`: nothing is deleted in cascade.

## 12. Project layout

```
backend/
├── app/
│   ├── main.py            # FastAPI app, routers, error handlers
│   ├── core/              # config (.env), database engine/session, security (hash, JWT), errors
│   ├── models/            # SQLAlchemy models (mirror duoskills_schema.sql)
│   ├── schemas/           # Pydantic request/response models
│   ├── crud/              # simple data access + ownership (accounts, skills, experiences, evidence)
│   ├── services/          # workflows & trust logic (verifications, documents, recommendations, signatures, trust, history, access)
│   ├── dependencies/      # get_current_user, require_student, require_recommender
│   └── api/               # FastAPI routers (thin: validate, call crud/service, return)
├── database/              # schema + SQL tests (+ local .db files, git-ignored)
├── tests/                 # pytest suite
├── storage/               # uploaded files (git-ignored)
├── requirements.txt / requirements-dev.txt / pytest.ini / .env.exemple
```
