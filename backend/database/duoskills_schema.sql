-- ============================================================
-- DuoSkills - SQLite schema
-- Version: validated first implementation
-- 19 tables | FK enforcement | composite FKs | integrity triggers
-- ============================================================

PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

-- 1. STUDENT
CREATE TABLE Student (
    student_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (instr(email, '@') > 1),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'DISABLED', 'DELETION_PENDING', 'ANONYMIZED')),
    deletion_requested_at TEXT,
    deleted_at TEXT,
    anonymized_at TEXT,
    CHECK (deleted_at IS NULL OR deletion_requested_at IS NOT NULL),
    CHECK (anonymized_at IS NULL OR deleted_at IS NOT NULL),
    CHECK (status <> 'DELETION_PENDING' OR deletion_requested_at IS NOT NULL),
    CHECK (status <> 'ANONYMIZED' OR anonymized_at IS NOT NULL)
);

-- 2. RECOMMENDER
CREATE TABLE Recommender (
    recommender_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (instr(email, '@') > 1),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'DISABLED', 'DELETION_PENDING', 'ANONYMIZED')),
    deletion_requested_at TEXT,
    deleted_at TEXT,
    anonymized_at TEXT,
    CHECK (deleted_at IS NULL OR deletion_requested_at IS NOT NULL),
    CHECK (anonymized_at IS NULL OR deleted_at IS NOT NULL),
    CHECK (status <> 'DELETION_PENDING' OR deletion_requested_at IS NOT NULL),
    CHECK (status <> 'ANONYMIZED' OR anonymized_at IS NOT NULL)
);

-- 3. SKILL
CREATE TABLE Skill (
    skill_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT,
    category TEXT
);

-- 4. STUDENT_SKILL
CREATE TABLE StudentSkill (
    student_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    level TEXT NOT NULL
        CHECK (level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')),
    PRIMARY KEY (student_id, skill_id),
    FOREIGN KEY (student_id) REFERENCES Student(student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (skill_id) REFERENCES Skill(skill_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 5. EXPERIENCE
CREATE TABLE Experience (
    experience_id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT,
    start_date TEXT,
    end_date TEXT,
    UNIQUE (experience_id, student_id),
    CHECK (start_date IS NULL OR date(start_date) IS NOT NULL),
    CHECK (end_date IS NULL OR date(end_date) IS NOT NULL),
    CHECK (end_date IS NULL OR start_date IS NULL OR date(end_date) >= date(start_date)),
    FOREIGN KEY (student_id) REFERENCES Student(student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 6. EXPERIENCE_SKILL
CREATE TABLE ExperienceSkill (
    experience_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    PRIMARY KEY (experience_id, skill_id),
    FOREIGN KEY (experience_id) REFERENCES Experience(experience_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (skill_id) REFERENCES Skill(skill_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 7. EVIDENCE
CREATE TABLE Evidence (
    evidence_id INTEGER PRIMARY KEY,
    experience_id INTEGER NOT NULL,
    created_by_student_id INTEGER NOT NULL,
    evidence_type TEXT NOT NULL
        CHECK (evidence_type IN ('DOCUMENTARY', 'DIGITAL_LINK', 'PHYSICAL_ARTIFACT', 'THIRD_PARTY_CONFIRMATION', 'OTHER')),
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (evidence_id, created_by_student_id),
    FOREIGN KEY (experience_id, created_by_student_id)
        REFERENCES Experience(experience_id, student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 8. VERIFICATION
CREATE TABLE Verification (
    verification_id INTEGER PRIMARY KEY,
    recommender_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'COMPLETED', 'CANCELLED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    completed_at TEXT,
    CHECK (completed_at IS NULL OR julianday(completed_at) >= julianday(created_at)),
    CHECK ((status = 'COMPLETED' AND completed_at IS NOT NULL)
        OR (status <> 'COMPLETED' AND completed_at IS NULL)),
    FOREIGN KEY (recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 9. VERIFICATION_EVIDENCE
CREATE TABLE VerificationEvidence (
    verification_id INTEGER NOT NULL,
    evidence_id INTEGER NOT NULL,
    submitted_by_student_id INTEGER NOT NULL,
    result TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (result IN ('PENDING', 'ACCEPTED', 'REJECTED', 'NEEDS_INFO')),
    decision_comment TEXT,
    submitted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    decided_at TEXT,
    PRIMARY KEY (verification_id, evidence_id),
    CHECK (decided_at IS NULL OR julianday(decided_at) >= julianday(submitted_at)),
    CHECK ((result IN ('PENDING', 'NEEDS_INFO') AND decided_at IS NULL)
        OR (result IN ('ACCEPTED', 'REJECTED') AND decided_at IS NOT NULL)),
    CHECK (result <> 'REJECTED' OR length(trim(COALESCE(decision_comment, ''))) > 0),
    FOREIGN KEY (verification_id) REFERENCES Verification(verification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (evidence_id, submitted_by_student_id)
        REFERENCES Evidence(evidence_id, created_by_student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 10. JUSTIFICATION
CREATE TABLE Justification (
    justification_id INTEGER PRIMARY KEY,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    justification_type TEXT NOT NULL
        CHECK (justification_type IN ('EXPLANATION', 'CORROBORATION', 'CONTEXT', 'OTHER')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    creator_student_id INTEGER,
    creator_recommender_id INTEGER,
    CHECK ((creator_student_id IS NOT NULL AND creator_recommender_id IS NULL)
        OR (creator_student_id IS NULL AND creator_recommender_id IS NOT NULL)),
    FOREIGN KEY (creator_student_id) REFERENCES Student(student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (creator_recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 11. VERIFICATION_JUSTIFICATION
CREATE TABLE VerificationJustification (
    verification_id INTEGER NOT NULL,
    justification_id INTEGER NOT NULL,
    PRIMARY KEY (verification_id, justification_id),
    FOREIGN KEY (verification_id) REFERENCES Verification(verification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (justification_id) REFERENCES Justification(justification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 12. VERIFICATION_EVIDENCE_JUSTIFICATION
CREATE TABLE VerificationEvidenceJustification (
    verification_id INTEGER NOT NULL,
    evidence_id INTEGER NOT NULL,
    justification_id INTEGER NOT NULL,
    PRIMARY KEY (verification_id, evidence_id, justification_id),
    FOREIGN KEY (verification_id, evidence_id)
        REFERENCES VerificationEvidence(verification_id, evidence_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (verification_id, justification_id)
        REFERENCES VerificationJustification(verification_id, justification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 13. DOCUMENT
CREATE TABLE Document (
    document_id INTEGER PRIMARY KEY,
    document_type TEXT NOT NULL CHECK (length(trim(document_type)) > 0),
    file_name TEXT NOT NULL CHECK (length(trim(file_name)) > 0),
    file_path TEXT NOT NULL CHECK (length(trim(file_path)) > 0),
    file_hash TEXT NOT NULL CHECK (
        length(file_hash) = 64 AND file_hash NOT GLOB '*[^0-9a-f]*'
    ),
    integrity_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (integrity_status IN ('PENDING', 'VALID', 'INVALID')),
    authenticity_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (authenticity_status IN ('PENDING', 'AUTHENTIC', 'NOT_AUTHENTICATED', 'REJECTED')),
    uploaded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    uploaded_by_student_id INTEGER,
    uploaded_by_recommender_id INTEGER,
    CHECK ((uploaded_by_student_id IS NOT NULL AND uploaded_by_recommender_id IS NULL)
        OR (uploaded_by_student_id IS NULL AND uploaded_by_recommender_id IS NOT NULL)),
    FOREIGN KEY (uploaded_by_student_id) REFERENCES Student(student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (uploaded_by_recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 14. JUSTIFICATION_DOCUMENT
CREATE TABLE JustificationDocument (
    justification_id INTEGER NOT NULL,
    document_id INTEGER NOT NULL,
    PRIMARY KEY (justification_id, document_id),
    FOREIGN KEY (justification_id) REFERENCES Justification(justification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (document_id) REFERENCES Document(document_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 15. RECOMMENDATION
CREATE TABLE Recommendation (
    recommendation_id INTEGER PRIMARY KEY,
    recommender_id INTEGER NOT NULL,
    experience_id INTEGER NOT NULL,
    content TEXT NOT NULL CHECK (length(trim(content)) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'FINALIZED')),
    FOREIGN KEY (recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (experience_id) REFERENCES Experience(experience_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 16. RECOMMENDATION_SKILL
CREATE TABLE RecommendationSkill (
    recommendation_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    PRIMARY KEY (recommendation_id, skill_id),
    FOREIGN KEY (recommendation_id) REFERENCES Recommendation(recommendation_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (skill_id) REFERENCES Skill(skill_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 17. RECOMMENDATION_DOCUMENT
CREATE TABLE RecommendationDocument (
    recommendation_id INTEGER NOT NULL,
    document_id INTEGER NOT NULL,
    PRIMARY KEY (recommendation_id, document_id),
    FOREIGN KEY (recommendation_id) REFERENCES Recommendation(recommendation_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (document_id) REFERENCES Document(document_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 18. DIGITAL_SIGNATURE
CREATE TABLE DigitalSignature (
    signature_id INTEGER PRIMARY KEY,
    recommender_id INTEGER NOT NULL,
    recommendation_id INTEGER,
    verification_id INTEGER,
    evidence_id INTEGER,
    algorithm TEXT NOT NULL CHECK (length(trim(algorithm)) > 0),
    signature_value TEXT NOT NULL CHECK (length(signature_value) > 0),
    signed_content_hash TEXT NOT NULL CHECK (length(signed_content_hash) > 0),
    signed_content_reference TEXT,
    certificate_reference TEXT,
    verification_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (verification_status IN ('PENDING', 'VALID', 'INVALID')),
    signed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        (recommendation_id IS NOT NULL AND verification_id IS NULL AND evidence_id IS NULL)
        OR
        (recommendation_id IS NULL AND verification_id IS NOT NULL AND evidence_id IS NOT NULL)
    ),
    FOREIGN KEY (recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (recommendation_id) REFERENCES Recommendation(recommendation_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (verification_id, evidence_id)
        REFERENCES VerificationEvidence(verification_id, evidence_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- 19. VERIFICATION_HISTORY
CREATE TABLE VerificationHistory (
    history_id INTEGER PRIMARY KEY,
    verification_id INTEGER NOT NULL,
    actor_student_id INTEGER,
    actor_recommender_id INTEGER,
    event_type TEXT NOT NULL
        CHECK (event_type IN ('CREATED', 'EVIDENCE_ADDED', 'EVIDENCE_SUBMITTED', 'DECISION_RECORDED',
                              'JUSTIFICATION_ADDED', 'DOCUMENT_ADDED', 'STATUS_CHANGED',
                              'COMPLETED', 'CANCELLED', 'OTHER')),
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((actor_student_id IS NULL AND actor_recommender_id IS NULL)
        OR (actor_student_id IS NOT NULL AND actor_recommender_id IS NULL)
        OR (actor_student_id IS NULL AND actor_recommender_id IS NOT NULL)),
    FOREIGN KEY (verification_id) REFERENCES Verification(verification_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (actor_student_id) REFERENCES Student(student_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (actor_recommender_id) REFERENCES Recommender(recommender_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

-- ============================================================
-- TRIGGERS: business rules not expressible with ordinary CHECK/FK
-- ============================================================

-- An evidence record becomes immutable after its first submission.
CREATE TRIGGER trg_evidence_immutable_after_submission
BEFORE UPDATE ON Evidence
WHEN EXISTS (SELECT 1 FROM VerificationEvidence ve WHERE ve.evidence_id = OLD.evidence_id)
BEGIN
    SELECT RAISE(ABORT, 'Evidence cannot be modified after submission');
END;

-- A verification can only be completed when every submitted evidence has
-- a final decision and at least one linked justification with a document.
CREATE TRIGGER trg_verification_completion_guard
BEFORE UPDATE OF status ON Verification
WHEN NEW.status = 'COMPLETED' AND OLD.status <> 'COMPLETED'
BEGIN
    SELECT CASE WHEN OLD.status = 'CANCELLED'
        THEN RAISE(ABORT, 'A cancelled verification cannot be completed') END;

    SELECT CASE WHEN NOT EXISTS (
        SELECT 1 FROM VerificationEvidence ve
        WHERE ve.verification_id = NEW.verification_id
    ) THEN RAISE(ABORT, 'A verification requires at least one evidence') END;

    SELECT CASE WHEN EXISTS (
        SELECT 1 FROM VerificationEvidence ve
        WHERE ve.verification_id = NEW.verification_id
          AND ve.result NOT IN ('ACCEPTED', 'REJECTED')
    ) THEN RAISE(ABORT, 'Every evidence requires a final decision') END;

    SELECT CASE WHEN EXISTS (
        SELECT 1
        FROM VerificationEvidence ve
        WHERE ve.verification_id = NEW.verification_id
          AND NOT EXISTS (
              SELECT 1
              FROM VerificationEvidenceJustification vej
              JOIN JustificationDocument jd
                ON jd.justification_id = vej.justification_id
              JOIN Document d ON d.document_id = jd.document_id
              WHERE vej.verification_id = ve.verification_id
                AND vej.evidence_id = ve.evidence_id
                AND d.integrity_status = 'VALID'
                AND d.authenticity_status = 'AUTHENTIC'
          )
    ) THEN RAISE(ABORT, 'Every evidence requires an authenticated supporting document') END;

    SELECT CASE WHEN NEW.completed_at IS NULL
        THEN RAISE(ABORT, 'completed_at is required when completing a verification') END;
END;

-- Do not add or change evidence/decisions after a verification is completed/cancelled.
CREATE TRIGGER trg_verification_evidence_insert_guard
BEFORE INSERT ON VerificationEvidence
WHEN (SELECT status FROM Verification WHERE verification_id = NEW.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Evidence can only be added to a draft verification');
END;

CREATE TRIGGER trg_verification_evidence_update_guard
BEFORE UPDATE ON VerificationEvidence
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Evidence decisions cannot be changed after verification is closed');
END;

CREATE TRIGGER trg_verification_evidence_delete_guard
BEFORE DELETE ON VerificationEvidence
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Evidence cannot be removed after verification is closed');
END;

-- A recommendation must contain at least one skill before finalization.
CREATE TRIGGER trg_recommendation_finalize_guard
BEFORE UPDATE OF status ON Recommendation
WHEN NEW.status = 'FINALIZED' AND OLD.status <> 'FINALIZED'
BEGIN
    SELECT CASE WHEN OLD.status = 'FINALIZED'
        THEN RAISE(ABORT, 'Recommendation is already finalized') END;
    SELECT CASE WHEN NOT EXISTS (
        SELECT 1 FROM RecommendationSkill rs
        WHERE rs.recommendation_id = NEW.recommendation_id
    ) THEN RAISE(ABORT, 'A recommendation requires at least one skill') END;
END;

-- Finalized recommendation core content is immutable.
CREATE TRIGGER trg_finalized_recommendation_immutable
BEFORE UPDATE ON Recommendation
WHEN OLD.status = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'A finalized recommendation is immutable');
END;

CREATE TRIGGER trg_recommendation_skill_insert_guard
BEFORE INSERT ON RecommendationSkill
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = NEW.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change skills of a finalized recommendation');
END;
CREATE TRIGGER trg_recommendation_skill_update_guard
BEFORE UPDATE ON RecommendationSkill
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = OLD.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change skills of a finalized recommendation');
END;
CREATE TRIGGER trg_recommendation_skill_delete_guard
BEFORE DELETE ON RecommendationSkill
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = OLD.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change skills of a finalized recommendation');
END;

CREATE TRIGGER trg_recommendation_document_insert_guard
BEFORE INSERT ON RecommendationDocument
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = NEW.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents of a finalized recommendation');
END;
CREATE TRIGGER trg_recommendation_document_update_guard
BEFORE UPDATE ON RecommendationDocument
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = OLD.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents of a finalized recommendation');
END;
CREATE TRIGGER trg_recommendation_document_delete_guard
BEFORE DELETE ON RecommendationDocument
WHEN (SELECT status FROM Recommendation WHERE recommendation_id = OLD.recommendation_id) = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents of a finalized recommendation');
END;

-- Signature authorization and target-state validation.
CREATE TRIGGER trg_signature_authorization
BEFORE INSERT ON DigitalSignature
BEGIN
    SELECT CASE
      WHEN NEW.recommendation_id IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM Recommendation r
           WHERE r.recommendation_id = NEW.recommendation_id
             AND r.recommender_id = NEW.recommender_id
             AND r.status = 'FINALIZED'
       )
      THEN RAISE(ABORT, 'Signer must be the author of a finalized recommendation')
    END;

    SELECT CASE
      WHEN NEW.verification_id IS NOT NULL
       AND NOT EXISTS (
           SELECT 1
           FROM Verification v
           JOIN VerificationEvidence ve ON ve.verification_id = v.verification_id
           WHERE v.verification_id = NEW.verification_id
             AND ve.evidence_id = NEW.evidence_id
             AND v.recommender_id = NEW.recommender_id
             AND v.status = 'COMPLETED'
             AND ve.result = 'ACCEPTED'
       )
      THEN RAISE(ABORT, 'Signer must be the responsible recommender for an accepted evidence in a completed verification')
    END;
END;

-- Signatures and verification history are append-only.
CREATE TRIGGER trg_signature_no_update
BEFORE UPDATE ON DigitalSignature
BEGIN
    SELECT RAISE(ABORT, 'Digital signatures are immutable');
END;
CREATE TRIGGER trg_signature_no_delete
BEFORE DELETE ON DigitalSignature
BEGIN
    SELECT RAISE(ABORT, 'Digital signatures cannot be deleted');
END;

CREATE TRIGGER trg_history_no_update
BEFORE UPDATE ON VerificationHistory
BEGIN
    SELECT RAISE(ABORT, 'Verification history is append-only');
END;
CREATE TRIGGER trg_history_no_delete
BEFORE DELETE ON VerificationHistory
BEGIN
    SELECT RAISE(ABORT, 'Verification history cannot be deleted');
END;

-- Once a verification is closed, its justification links are immutable.
CREATE TRIGGER trg_verification_justification_insert_guard
BEFORE INSERT ON VerificationJustification
WHEN (SELECT status FROM Verification WHERE verification_id = NEW.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change justifications of a closed verification');
END;
CREATE TRIGGER trg_verification_justification_update_guard
BEFORE UPDATE ON VerificationJustification
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change justifications of a closed verification');
END;
CREATE TRIGGER trg_verification_justification_delete_guard
BEFORE DELETE ON VerificationJustification
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change justifications of a closed verification');
END;

CREATE TRIGGER trg_evidence_justification_insert_guard
BEFORE INSERT ON VerificationEvidenceJustification
WHEN (SELECT status FROM Verification WHERE verification_id = NEW.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change evidence justifications of a closed verification');
END;
CREATE TRIGGER trg_evidence_justification_update_guard
BEFORE UPDATE ON VerificationEvidenceJustification
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change evidence justifications of a closed verification');
END;
CREATE TRIGGER trg_evidence_justification_delete_guard
BEFORE DELETE ON VerificationEvidenceJustification
WHEN (SELECT status FROM Verification WHERE verification_id = OLD.verification_id) <> 'DRAFT'
BEGIN
    SELECT RAISE(ABORT, 'Cannot change evidence justifications of a closed verification');
END;

-- A justification/document link used by a completed verification is frozen.
CREATE TRIGGER trg_justification_document_insert_guard
BEFORE INSERT ON JustificationDocument
WHEN EXISTS (
    SELECT 1 FROM VerificationJustification vj
    JOIN Verification v ON v.verification_id = vj.verification_id
    WHERE vj.justification_id = NEW.justification_id AND v.status = 'COMPLETED'
)
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents supporting a completed verification');
END;
CREATE TRIGGER trg_justification_document_update_guard
BEFORE UPDATE ON JustificationDocument
WHEN EXISTS (
    SELECT 1 FROM VerificationJustification vj
    JOIN Verification v ON v.verification_id = vj.verification_id
    WHERE vj.justification_id = OLD.justification_id AND v.status = 'COMPLETED'
)
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents supporting a completed verification');
END;
CREATE TRIGGER trg_justification_document_delete_guard
BEFORE DELETE ON JustificationDocument
WHEN EXISTS (
    SELECT 1 FROM VerificationJustification vj
    JOIN Verification v ON v.verification_id = vj.verification_id
    WHERE vj.justification_id = OLD.justification_id AND v.status = 'COMPLETED'
)
BEGIN
    SELECT RAISE(ABORT, 'Cannot change documents supporting a completed verification');
END;

-- Freeze justifications and documents used by completed verifications.
CREATE TRIGGER trg_justification_immutable_when_completed
BEFORE UPDATE ON Justification
WHEN EXISTS (
    SELECT 1 FROM VerificationJustification vj
    JOIN Verification v ON v.verification_id = vj.verification_id
    WHERE vj.justification_id = OLD.justification_id AND v.status = 'COMPLETED'
)
BEGIN
    SELECT RAISE(ABORT, 'Justification used by a completed verification is immutable');
END;
CREATE TRIGGER trg_document_immutable_when_completed
BEFORE UPDATE ON Document
WHEN EXISTS (
    SELECT 1 FROM JustificationDocument jd
    JOIN VerificationJustification vj ON vj.justification_id = jd.justification_id
    JOIN Verification v ON v.verification_id = vj.verification_id
    WHERE jd.document_id = OLD.document_id AND v.status = 'COMPLETED'
)
BEGIN
    SELECT RAISE(ABORT, 'Document used by a completed verification is immutable');
END;

-- Finalized recommendations cannot be physically deleted.
CREATE TRIGGER trg_finalized_recommendation_no_delete
BEFORE DELETE ON Recommendation
WHEN OLD.status = 'FINALIZED'
BEGIN
    SELECT RAISE(ABORT, 'A finalized recommendation cannot be deleted');
END;

-- Enforce allowed account status transitions.
CREATE TRIGGER trg_student_status_transition
BEFORE UPDATE OF status ON Student
WHEN NEW.status <> OLD.status
BEGIN
    SELECT CASE WHEN NOT (
        (OLD.status = 'ACTIVE' AND NEW.status IN ('DISABLED', 'DELETION_PENDING')) OR
        (OLD.status = 'DISABLED' AND NEW.status IN ('ACTIVE', 'DELETION_PENDING')) OR
        (OLD.status = 'DELETION_PENDING' AND NEW.status IN ('DISABLED', 'ANONYMIZED'))
    ) THEN RAISE(ABORT, 'Invalid student account status transition') END;
END;
CREATE TRIGGER trg_recommender_status_transition
BEFORE UPDATE OF status ON Recommender
WHEN NEW.status <> OLD.status
BEGIN
    SELECT CASE WHEN NOT (
        (OLD.status = 'ACTIVE' AND NEW.status IN ('DISABLED', 'DELETION_PENDING')) OR
        (OLD.status = 'DISABLED' AND NEW.status IN ('ACTIVE', 'DELETION_PENDING')) OR
        (OLD.status = 'DELETION_PENDING' AND NEW.status IN ('DISABLED', 'ANONYMIZED'))
    ) THEN RAISE(ABORT, 'Invalid recommender account status transition') END;
END;

-- A closed verification is a historical record: no further updates/deletes.
CREATE TRIGGER trg_closed_verification_no_update
BEFORE UPDATE ON Verification
WHEN OLD.status IN ('COMPLETED', 'CANCELLED')
BEGIN
    SELECT RAISE(ABORT, 'A closed verification is immutable');
END;
CREATE TRIGGER trg_closed_verification_no_delete
BEFORE DELETE ON Verification
WHEN OLD.status IN ('COMPLETED', 'CANCELLED')
BEGIN
    SELECT RAISE(ABORT, 'A closed verification cannot be deleted');
END;

-- A verification's status cannot be changed once it is completed or cancelled.
CREATE TRIGGER trg_verification_closed_status_immutable
BEFORE UPDATE OF status ON Verification
WHEN OLD.status IN ('COMPLETED', 'CANCELLED')
BEGIN
    SELECT RAISE(ABORT, 'A closed verification cannot change status');
END;

-- Keep completed_at consistent when changing status to CANCELLED/DRAFT.
CREATE TRIGGER trg_verification_completed_at_guard
BEFORE UPDATE OF completed_at ON Verification
WHEN NEW.status <> 'COMPLETED' AND NEW.completed_at IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'completed_at must be NULL unless status is COMPLETED');
END;

COMMIT;

-- Reminder: PRAGMA foreign_keys = ON must be executed for EVERY connection.
