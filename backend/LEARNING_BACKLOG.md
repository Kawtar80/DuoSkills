# Learning backlog

Concepts used in this backend that you should understand before maintaining it.
Update the **Status** column as you study: `Not studied` → `Partial` → `Understood`.

| # | Concept | Where in the code | Why it matters | Priority | Status |
|---|---|---|---|---|---|
| 1 | SQLAlchemy sessions & transactions (`commit`, `rollback`, `flush`) | `core/database.py`, every service | One request = one transaction; `flush` lets triggers check a step before the commit | High | Not studied |
| 2 | FastAPI dependency injection (`Depends`) | `dependencies/auth.py`, every router | How the DB session and the current user reach each endpoint | High | Not studied |
| 3 | Pydantic validation (`extra="forbid"`, `Annotated`, validators) | `schemas/` | All input is checked here (422); blocks mass assignment | High | Not studied |
| 4 | Authentication vs authorization; ownership checks | `dependencies/auth.py`, `services/access.py` | Being logged in ≠ allowed to touch a record; 404 vs 403 convention | High | Not studied |
| 5 | JWT (claims, `exp`, signature, why we fix the algorithm) | `core/security.py` | Token forgery / expiry; never trust the token's `alg` | High | Not studied |
| 6 | Password hashing with Argon2 (salt, slow hashes, timing) | `core/security.py`, `crud/accounts.py` | Never store or compare plain passwords | High | Not studied |
| 7 | SQLite constraints & triggers (FK, CHECK, UNIQUE, `RAISE(ABORT)`) | `database/duoskills_schema.sql` | The database is the last line of defense for business rules | High | Partial (you wrote it) |
| 8 | `PRAGMA foreign_keys` and SQLAlchemy events | `core/database.py` | Without it SQLite silently ignores all FKs | High | Not studied |
| 9 | pytest fixtures, `TestClient`, dependency overrides | `tests/conftest.py` | How tests get an isolated DB and logged-in users | High | Not studied |
| 10 | Mapping DB errors to HTTP (IntegrityError → 409) | `core/database.py`, `core/errors.py` | Clean API errors without leaking schema details | Medium | Not studied |
| 11 | SHA-256 hashing & file integrity | `services/documents.py` | Detecting modified documents | Medium | Not studied |
| 12 | HMAC & canonical JSON signatures; HMAC vs public-key signatures | `services/signatures.py` | How tampering is detected and the limits of server-held keys | Medium | Not studied |
| 13 | Append-only audit logs | `services/history.py`, history triggers | Traceability of verification actions | Medium | Not studied |
| 14 | SQLAlchemy 2.0 query style (`select`, `exists`, joins, subquery count) | `crud/`, `services/` | Reading and writing every query in the project | Medium | Not studied |
| 15 | Composite primary/foreign keys | `models/evidence.py`, `verification_evidence.py` | Why evidence cannot be attached to someone else's experience | Medium | Partial |
| 16 | Secure file uploads (size limit, magic bytes, path traversal) | `services/documents.py` | Uploads are a classic attack surface | Medium | Not studied |
| 17 | Pagination (`limit`/`offset`) and filtering | `schemas/common.py`, list endpoints | Bounded responses | Low | Not studied |
| 18 | Environment configuration & secret management | `core/config.py`, `.env.exemple` | Never hardcode secrets; rotation consequences | Low | Not studied |
| 19 | Soft delete / anonymization (GDPR) | `crud/accounts.py` | Deleting personal data without breaking history | Low | Not studied |
| 20 | Explainable scoring | `services/trust.py` | Trust must be justified, not arbitrary | Low | Not studied |
| 21 | CORS (origins, preflight `OPTIONS`, why no `*` with credentials) | `core/config.py`, `main.py` | Needed for the browser frontend; a misconfiguration lets any site call the API | High | Not studied |
| 22 | Sybil attacks and identity trust (fake accounts vouching for each other) | `services/trust.py`, DEVELOPMENT_NOTES §17 | The main remaining limitation of the trust model | High | Not studied |
| 23 | Deriving state from an audit log | `services/documents.py::authenticated_in_verification` | How per-verification authenticity is proven without a new column | Medium | Not studied |
| 24 | Regression tests from security findings | `tests/test_audit_regressions.py` | Each fixed vulnerability stays fixed | Medium | Not studied |

## Recommended learning order

1. **Python typing + Pydantic** (#3): you read schemas everywhere.
2. **FastAPI basics + `Depends`** (#2): follow one request from router to response.
3. **SQLAlchemy session, `select`, transactions** (#1, #14, #8).
4. **Constraints & triggers** (#7, #15, #10): link your SQL schema to the 409 errors.
5. **pytest** (#9): run `pytest -v tests/test_workflow.py`, then read it step by step.
6. **Auth** (#6, #5, #4): hashing, tokens, then ownership.
7. **Trust features** (#11, #12, #13, #16): documents, signatures, history.
8. **CORS and identity trust** (#21, #22).
9. The rest (#17–#20, #23, #24).

Suggested exercise: trace `POST /verifications/{id}/complete` from
`api/verifications.py` → `services/verifications.py::complete` → triggers in
the SQL schema → `services/signatures.py`, then explain it in your own words.
