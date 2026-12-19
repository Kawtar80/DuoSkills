# Development notes — technical decisions

Each entry: **what**, **why**, **alternatives**, **concepts**, **limitations**.

---

## 0. Audit findings (starting point, 2026-12-14)

- **Existing and kept:** 19 SQLAlchemy models matching the 19 tables of
  `database/duoskills_schema.sql` (checked automatically: same columns,
  PKs, FKs, unique indexes and CHECK counts). The SQL schema with 36 triggers,
  the SQL test script, and the FastAPI app with `/` and `/db-check`.
- **Missing:** schemas, CRUD, routers, services, authentication and Python
  tests (`app/api`, `app/schemas`, `app/services` and `tests/` were empty).
- **Critical bug fixed:** `PRAGMA foreign_keys = ON` was never executed by
  the app, so SQLite ignored **all** foreign keys (including the composite
  FKs that tie evidence to its owner).
- Models define no ORM `relationship()`s. That is fine: queries are
  explicit. Models also carry no triggers, so the DB must always be created
  from the SQL file, never from `Base.metadata.create_all()`.
- **No schema change was made.** The existing data model is respected as-is.

## 1. Foreign keys on every connection

- **What:** `create_db_engine()` registers a SQLAlchemy `connect` event that
  runs `PRAGMA foreign_keys = ON`.
- **Why:** SQLite turns FKs off by default *per connection*.
- **Concept:** SQLAlchemy events, connection pool.

## 2. Configuration via environment

- **What:** `app/core/config.py` reads `.env` (python-dotenv). Secrets are
  required, and the app refuses to start without them.
- **Alternative:** `pydantic-settings` (one more dependency, not needed).

## 3. Error handling

- **What:** services raise `NotFoundError` / `ForbiddenError` /
  `ConflictError` / `BadRequestError` (`app/core/errors.py`). One handler
  converts them into `{"detail": ...}` with the right status code.
  `commit_or_conflict()` turns a database `IntegrityError` into a 409 and
  rolls back the transaction.
- **Why:** services stay independent of HTTP, and every DB rule violation
  gives a clean 409 instead of a 500.
- **Safety:** raw SQLite messages (`UNIQUE constraint failed: Student.email`)
  are replaced by neutral text. Trigger messages (written for humans) are
  passed through.
- **Convention:** "not yours" = **404**, so the API does not reveal that a
  record exists. "Yours, but wrong role/action" = **403**.

## 4. Authentication (JWT + Argon2)

- **What:** `pwdlib[argon2]` for password hashing, and `PyJWT` for HS256
  access tokens (60 min). The token subject is `"student:12"` or
  `"recommender:3"`, because ids come from two tables and can collide. The
  account is re-loaded on every request and must be `ACTIVE`.
- **Why:** these libraries are the ones used in the official FastAPI
  tutorial. Argon2id is the current recommendation for passwords.
- **Alternatives:** bcrypt/passlib (passlib is unmaintained), stdlib scrypt
  (fine, but more custom code), sessions/cookies (needs CSRF protection).
- **Login body is JSON** with a `role` field (not the OAuth2 form), because
  the same email may exist as both a student and a recommender. In `/docs`,
  paste the token into **Authorize** (HTTP Bearer).
- **Limitations:** no refresh tokens, no logout or token revocation (a token
  stays valid until expiry unless the account is disabled or deleted), no
  rate limiting on login, and no email verification.

## 5. Mass-assignment protection

- **What:** every request schema uses `extra="forbid"`, so sending
  `status`, `student_id`, `password_hash`... returns 422. Owner ids always
  come from the token, never from the body.

## 6. Layering: api → crud/services → models

- `api/` routers are thin (validation, dependencies, response shape).
- `crud/` is for simple entities (accounts, skills, experiences, evidence).
- `services/` holds multi-table workflows and trust logic. `services/access.py`
  centralizes **all** "who can see what" rules.
- Response dicts are built explicitly (`to_out`) so no model is exposed directly.

## 7. Verification ownership

- **Problem:** the `Verification` table has no student column.
- **Decision:** a verification is created **with** its first evidence (in
  one transaction). The owner student is the `submitted_by_student_id` of
  its evidence rows. The service guarantees that all evidence comes from the
  same student and that the last evidence cannot be withdrawn.
- **Alternative:** add `student_id` to `Verification` (a schema migration,
  cleaner long term; proposed, not applied).

## 8. Who may recommend what

- **Problem:** without an "invitation" table, any recommender could
  recommend any experience.
- **Decision:** a recommender may recommend (and read) an experience only if
  the student chose them to verify evidence of that experience (in a
  verification that was not cancelled). Students only see FINALIZED
  recommendations.

## 9. Evidence status (derived)

- The `Evidence` table has no status column. `verification_status` is
  **computed** (`NOT_SUBMITTED / PENDING / VERIFIED / REJECTED`) from its
  verifications, so it can never be out of date.

## 10. Locked records

- Evidence: locked once in any verification (the DB trigger and the service
  return the same rule, with a clearer message from the service).
- Experience: locked once evidence was submitted or a recommendation
  finalized. This rule is **service-only** (no trigger exists for it), and
  signatures include the experience text, so tampering would still be detected.
- Withdrawn evidence (from a DRAFT verification, before a decision) becomes
  editable again. The withdrawal is recorded in history.

## 11. Documents: integrity and authenticity

- **Integrity:** the server computes SHA-256 from the bytes it stores (the
  client never sends a hash). The hash is re-computed by
  `/integrity-check`, before marking AUTHENTIC, and for every supporting
  document at completion time.
- **Authenticity:** a human decision by the recommender assigned to a DRAFT
  verification that uses the document. It is recorded in history.
- **Upload hardening:** extension allow-list (pdf/png/jpg/jpeg/txt) +
  magic-byte check, 10 MB limit read in chunks, random stored file name (no
  path traversal), `file_path` never returned by the API.
- **Limitations:** no antivirus scan, files stored on the local disk, no
  check of the document's *issuer* (a forged PDF uploaded with a valid hash
  is still "intact"; that is why authenticity is a human decision).

## 12. Digital signatures (HMAC-SHA256)

- **What:** at finalization (recommendation) or completion (each ACCEPTED
  evidence), the server builds a canonical JSON payload of everything
  vouched for (content, skills, evidence, experience, document hashes),
  hashes it (SHA-256) and computes `HMAC-SHA256(SIGNATURE_SECRET_KEY,
  "HMAC-SHA256|key_id|recommender:id|hash")`. `/signatures/{id}/verify`
  rebuilds the payload from current data (including the experience's skills),
  re-hashes every signed file and compares both values (see §17, H1 and M2).
- **Why:** this detects any later change, even one made directly in the
  database. It needs no new dependency and is easy to understand.
- **Alternative:** per-recommender Ed25519 key pairs (`cryptography` lib)
  give real non-repudiation, but need key management. This is the recommended
  next step.
- **Limitations:** the server holds the key, so this proves "signed by
  DuoSkills on behalf of the authenticated recommender", not a personal
  signature. Rotating `SIGNATURE_SECRET_KEY` makes old signatures
  unverifiable (keep old keys by `key_id` if rotation is ever needed).
  The `verification_status` column is set once at insert (`VALID`) because the
  row is immutable. The live result comes from `/verify`.

## 13. Account deletion = anonymization

- **What:** `DELETE /accounts/me` goes ACTIVE → DELETION_PENDING → ANONYMIZED
  in one transaction (the trigger allows only those steps). Name, email and
  password are overwritten, and the row is kept.
- **Why:** every FK is `RESTRICT`, and history/signatures must survive.
- **Limitations:** the student's experiences and evidence remain (linked to
  the anonymous account). Free-text fields may still contain personal data.
  There is no grace period: deletion is immediate.

## 14. Skill catalog

- The catalog is shared and has no owner, so users can only create and read
  skills. Names are unique case-insensitively (service rule; no DB unique
  constraint exists). Edit/delete need an admin role (not implemented).

## 15. Confidence score

- Documented in `services/trust.py` and the README. It is computed on read,
  never stored, and returned with its full breakdown.

## 16. Tests

- Every test builds a new SQLite file from `duoskills_schema.sql` (real
  triggers) in a temp folder, and overrides `get_db`. Uploads go to a temp
  folder. Argon2 uses cheaper parameters **in tests only**.
- 89 tests: auth, CRUD, DB integrity, business rules, cross-user security,
  tampering detection, the full end-to-end flow, and the audit regressions
  (`tests/test_audit_regressions.py`, see section 17).

## 17. Security audit corrections (2026-12-14)

An internal security audit classified its findings by severity (H = high,
M = medium, L = low). The six corrections below were applied. **The SQL schema
was not modified** (no table, column, constraint or trigger changed). Each
correction is covered by a regression test in `tests/test_audit_regressions.py`.

### H1 — Skills linked to a verified experience (score inflation)
- **Problem:** after verification, a student could link a new skill (for
  example "Python") to the experience, and the verified evidence then counted
  for it (+25).
- **Fix:** `crud/experiences.py::_require_unlocked_skills` refuses both
  **link and unlink** (409) once the experience is locked (evidence submitted
  or recommendation finalized). The experience's `skill_ids` are now part of
  the **signed content** (`signatures._experience_payload`), so a skill added
  directly in the database invalidates the signature.
- **Trade-off:** to claim another skill for the same activity, the student
  creates a new experience. Signatures created *before* this change (none
  existed) would no longer verify, because the signed content format changed.

### H3 — CORS
- **Fix:** `CORS_ALLOWED_ORIGINS` (comma-separated exact origins) is
  parsed by `config.parse_cors_origins`. Wildcards and malformed origins stop
  the app at startup. `CORSMiddleware` is only added when the list is not empty,
  with `allow_credentials=False` (bearer tokens, no cookies) and explicit
  methods and headers.
- **Alternative:** a same-origin reverse proxy (no CORS at all).

### M4 / H2 — Distinct-recommender scoring, visible identity
- **Fix:** the verification component now counts **distinct recommenders**
  (25 each, max 50), like the endorsement component (20 each, max 40). One
  recommender can contribute at most **45**, however many evidence items they
  verify. Getting more requires several independent accounts.
- Recommender identity (`recommender_id`, name, email,
  `identity_verified: false`) is exposed on verifications, recommendations,
  signatures (`signer`), and in the trust breakdown (`verified_by`,
  `endorsed_by`). Trust and signature-check responses carry an
  `identity_disclaimer`.
- **Remaining limitation (H2, NOT fixed):** recommender accounts are **not
  identity-verified**. Anyone can register as a recommender with any email,
  and the self-check only compares exact emails. A student controlling one
  extra recommender account can still reach 45 points and produce valid
  signatures. **A valid signature or a high score proves that a DuoSkills
  account vouched, NOT who that person is in real life.** A real fix needs a
  schema change (email verification, institutional domains or manual vetting
  of recommenders) and was not started.

### M1 — Document authenticity per verification
- **Problem:** `Document.authenticity_status` is global, so a document
  authenticated in verification A counted in verification B, whose
  recommender never reviewed it.
- **Fix (no schema change):** completion now requires that **this
  verification's recommender, inside this verification**, last recorded the
  document as AUTHENTIC. The proof is read from the append-only history
  (`documents.authenticated_in_verification`). The events are written in one
  exact format by `authenticity_event_description`, and only
  `STATUS_CHANGED` events whose actor is the assigned recommender count.
  Confirming an unchanged status writes **history only** (no Document
  UPDATE), so a document frozen by a completed verification can still be
  reviewed in a new one.
- **Limitation:** this relies on a fixed description format in the history.
  A dedicated `VerificationDocumentReview` table would be cleaner (schema
  change, proposed).

### M2 — Signature verification re-hashes files
- **Fix:** `check_signature` re-computes the SHA-256 of every signed
  document's **actual file** (`files_intact`). A missing or modified file, a
  missing row or an invalid path gives `valid: false` with an explanation. If
  the signed record itself is gone, the check also fails safely (no 500).

### M5 — Account deletion cancels open verifications
- **Fix:** `crud/accounts.py::_cancel_open_verifications` cancels every DRAFT
  verification of the account (student: verifications of their evidence;
  recommender: assigned ones). Each gets a `CANCELLED` history entry, **in
  the same transaction** as the anonymization. COMPLETED verifications and
  their signatures are untouched.

### Open audit findings
M3 (rejected evidence still needs an authentic document: trigger change),
M6 (personal data retained after deletion), M7 (tokens survive a password
change), M8 (no login rate limiting), M9 (upload size enforced late, no
quota), and L1–L12 (deletion without password, free self-declared points,
skill-name race, etc.).

## Dependencies added

| Package | Why |
|---|---|
| `PyJWT` | access tokens |
| `pwdlib[argon2]` (+ argon2-cffi, cffi, pycparser) | password hashing |
| `python-multipart` | file uploads (`UploadFile`, `Form`) |
| *(none for the audit fixes)* | CORS uses FastAPI's built-in `CORSMiddleware` |
| `pytest`, `httpx` (dev) | tests / `TestClient` |

## Proposed schema migrations (not applied — require team approval)

1. `Verification.student_id` (makes ownership explicit).
2. `Student/Recommender.email_verified_at` + verification tokens (identity trust).
3. A `RecommendationRequest` table (explicit invitations).
4. An admin role for skill catalog moderation.
5. Recommender identity verification (fixes H2).
6. A per-verification document review table (cleaner M1).
7. Relax `trg_verification_completion_guard` for REJECTED evidence (M3).
