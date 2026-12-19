-- ============================================================
-- DuoSkills - Tests SQL du schema SQLite
-- A executer UNIQUEMENT sur une BASE DE TEST, jamais sur la base
-- contenant des donnees reelles.
--
-- Preparation (dans Bash, depuis le dossier backend/database) :
--   sqlite3 duoskills_test.db < duoskills_schema.sql
--   sqlite3 duoskills_test.db < duoskills_tests.sql
--
-- Le script affiche les commandes et les erreurs attendues.
-- Pour les tests marques [ERREUR ATTENDUE], une erreur SQLite
-- signifie que la contrainte a bloque l'operation comme prevu.
-- Si l'operation passe sans erreur, le test est FAIL.
--
-- IMPORTANT :
-- - Ne pas utiliser .bail on : les tests doivent continuer apres
--   les erreurs volontairement provoquees.
-- - PRAGMA foreign_keys est active pour cette connexion.
-- ============================================================

.bail off
.echo on
.headers on
.mode column

PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
PRAGMA integrity_check;
PRAGMA foreign_key_check;

-- ------------------------------------------------------------
-- 0. DONNEES FICTIVES DE PREPARATION
-- ------------------------------------------------------------
-- Les identifiants explicites rendent les tests reproductibles.
-- Si vous relancez ce fichier sur la meme base, les INSERT peuvent
-- echouer en doublon. Recréez alors duoskills_test.db.

INSERT INTO Student
(student_id, name, email, password_hash)
VALUES
(9101, 'Test Student', 'student.test@duoskills.invalid', 'hash_student');

INSERT INTO Recommender
(recommender_id, name, email, password_hash)
VALUES
(9201, 'Test Recommender', 'recommender.test@duoskills.invalid', 'hash_recommender');

INSERT INTO Skill (skill_id, name, description, category)
VALUES
(9301, 'Communication', 'Test skill', 'Soft skills'),
(9302, 'Teamwork', 'Second test skill', 'Soft skills');

INSERT INTO StudentSkill (student_id, skill_id, level)
VALUES (9101, 9301, 'INTERMEDIATE');

INSERT INTO Experience
(experience_id, student_id, title, description, start_date, end_date)
VALUES
(9401, 9101, 'Volunteer project', 'Fictional test experience',
 '2025-01-01', '2025-02-01');

INSERT INTO ExperienceSkill (experience_id, skill_id)
VALUES (9401, 9301);

INSERT INTO Evidence
(evidence_id, experience_id, created_by_student_id, evidence_type, description)
VALUES
(9501, 9401, 9101, 'DOCUMENTARY', 'Fictional evidence for SQL tests'),
(9502, 9401, 9101, 'DIGITAL_LINK', 'Second fictional evidence');

INSERT INTO Verification (verification_id, recommender_id)
VALUES (9601, 9201), (9602, 9201), (9603, 9201);

INSERT INTO VerificationEvidence
(verification_id, evidence_id, submitted_by_student_id)
VALUES
(9601, 9501, 9101),
(9602, 9502, 9101);

INSERT INTO Justification
(justification_id, description, justification_type, creator_student_id)
VALUES
(9701, 'Fictional explanation', 'EXPLANATION', 9101);

INSERT INTO Document
(document_id, document_type, file_name, file_path, file_hash,
 integrity_status, authenticity_status, uploaded_by_student_id)
VALUES
(9801, 'PDF', 'test-proof.pdf', '/tmp/test-proof.pdf',
 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
 'VALID', 'AUTHENTIC', 9101),
(9802, 'PDF', 'pending-proof.pdf', '/tmp/pending-proof.pdf',
 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
 'PENDING', 'PENDING', 9101);

INSERT INTO JustificationDocument (justification_id, document_id)
VALUES (9701, 9801);

INSERT INTO VerificationJustification (verification_id, justification_id)
VALUES (9601, 9701);

INSERT INTO VerificationEvidenceJustification
(verification_id, evidence_id, justification_id)
VALUES (9601, 9501, 9701);

INSERT INTO Recommendation
(recommendation_id, recommender_id, experience_id, content)
VALUES
(9901, 9201, 9401, 'Draft recommendation for tests'),
(9902, 9201, 9401, 'Recommendation to finalize');

INSERT INTO RecommendationSkill (recommendation_id, skill_id)
VALUES (9902, 9301);

INSERT INTO VerificationHistory
(history_id, verification_id, actor_recommender_id, event_type, description)
VALUES
(9951, 9601, 9201, 'CREATED', 'Test history entry');

-- ------------------------------------------------------------
-- 1. CONTRAINTES D'INTEGRITE (PK, UNIQUE, NOT NULL, CHECK)
-- ------------------------------------------------------------

-- TEST 1.1 [ERREUR ATTENDUE] : email UNIQUE (insensible a la casse).
INSERT INTO Student (student_id, name, email, password_hash)
VALUES (9102, 'Duplicate email', 'STUDENT.TEST@DUOSKILLS.INVALID', 'hash');

-- TEST 1.2 [ERREUR ATTENDUE] : nom obligatoire / CHECK non vide.
INSERT INTO Student (student_id, name, email, password_hash)
VALUES (9103, '   ', 'empty.name@duoskills.invalid', 'hash');

-- TEST 1.3 [ERREUR ATTENDUE] : niveau limite par CHECK.
INSERT INTO StudentSkill (student_id, skill_id, level)
VALUES (9101, 9302, 'MASTER');

-- TEST 1.4 [ERREUR ATTENDUE] : type de preuve limite par CHECK.
INSERT INTO Evidence
(evidence_id, experience_id, created_by_student_id, evidence_type)
VALUES (9503, 9401, 9101, 'UNKNOWN');

-- TEST 1.5 [ERREUR ATTENDUE] : date de fin anterieure a la date de debut.
INSERT INTO Experience
(experience_id, student_id, title, start_date, end_date)
VALUES (9402, 9101, 'Invalid dates', '2025-03-10', '2025-03-01');

-- TEST 1.6 [ERREUR ATTENDUE] : hash documentaire doit contenir 64 caracteres hexadecimaux.
INSERT INTO Document
(document_id, document_type, file_name, file_path, file_hash, uploaded_by_student_id)
VALUES (9803, 'PDF', 'bad.pdf', '/tmp/bad.pdf', 'xyz', 9101);

-- ------------------------------------------------------------
-- 2. RELATIONS PK / FK
-- ------------------------------------------------------------

-- TEST 2.1 [ERREUR ATTENDUE] : StudentSkill reference un etudiant inexistant.
INSERT INTO StudentSkill (student_id, skill_id, level)
VALUES (999999, 9301, 'BEGINNER');

-- TEST 2.2 [ERREUR ATTENDUE] : StudentSkill reference une competence inexistante.
INSERT INTO StudentSkill (student_id, skill_id, level)
VALUES (9101, 999999, 'BEGINNER');

-- TEST 2.3 [ERREUR ATTENDUE] : Evidence doit appartenir au meme etudiant
-- que l'experience (cle etrangere composite).
INSERT INTO Evidence
(evidence_id, experience_id, created_by_student_id, evidence_type)
VALUES (9504, 9401, 999999, 'OTHER');

-- TEST 2.4 [ERREUR ATTENDUE] : doublon de cle primaire composite.
INSERT INTO StudentSkill (student_id, skill_id, level)
VALUES (9101, 9301, 'ADVANCED');

-- TEST 2.5 : verifier les violations FK apres les tentatives precedentes.
PRAGMA foreign_key_check;

-- ------------------------------------------------------------
-- 3. REGLES METIER : PREUVES, VERIFICATIONS, RECOMMANDATIONS
-- ------------------------------------------------------------

-- TEST 3.1 [ERREUR ATTENDUE] : une preuve soumise ne peut plus etre modifiee.
UPDATE Evidence
SET description = 'Attempt to modify submitted evidence'
WHERE evidence_id = 9501;

-- TEST 3.2 [ERREUR ATTENDUE] : finaliser une recommandation sans competence.
UPDATE Recommendation
SET status = 'FINALIZED'
WHERE recommendation_id = 9901;

-- TEST 3.3 : finaliser une recommandation avec au moins une competence.
-- Cette operation doit reussir.
UPDATE Recommendation
SET status = 'FINALIZED'
WHERE recommendation_id = 9902;

-- TEST 3.4 [ERREUR ATTENDUE] : contenu d'une recommandation finalisee immuable.
UPDATE Recommendation
SET content = 'Modified after finalization'
WHERE recommendation_id = 9902;

-- TEST 3.5 [ERREUR ATTENDUE] : ajout de competence interdit apres finalisation.
INSERT INTO RecommendationSkill (recommendation_id, skill_id)
VALUES (9902, 9302);

-- TEST 3.6 [ERREUR ATTENDUE] : suppression de competence interdite apres finalisation.
DELETE FROM RecommendationSkill
WHERE recommendation_id = 9902 AND skill_id = 9301;

-- TEST 3.7 [ERREUR ATTENDUE] : une verification ne peut pas etre cloturee
-- sans decision finale pour chaque preuve.
UPDATE Verification
SET status = 'COMPLETED',
    completed_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE verification_id = 9602;

-- ------------------------------------------------------------
-- 4. TRIGGERS : CLOTURE, SIGNATURES, HISTORIQUE
-- ------------------------------------------------------------

-- TEST 4.1 : enregistrer une decision ACCEPTED pour la preuve 9501.
UPDATE VerificationEvidence
SET result = 'ACCEPTED',
    decided_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE verification_id = 9601 AND evidence_id = 9501;

-- TEST 4.2 : cloturer la verification 9601 avec justification et document
-- valide/authentifie deja lies. Cette operation doit reussir.
UPDATE Verification
SET status = 'COMPLETED',
    completed_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE verification_id = 9601;

-- TEST 4.3 [ERREUR ATTENDUE] : aucune decision ne peut etre modifiee
-- apres cloture de la verification.
UPDATE VerificationEvidence
SET decision_comment = 'Late change'
WHERE verification_id = 9601 AND evidence_id = 9501;

-- TEST 4.4 [ERREUR ATTENDUE] : ajout de preuve interdit apres cloture.
INSERT INTO VerificationEvidence
(verification_id, evidence_id, submitted_by_student_id)
VALUES (9601, 9502, 9101);

-- TEST 4.5 [ERREUR ATTENDUE] : historique append-only, UPDATE interdit.
UPDATE VerificationHistory
SET description = 'Attempt to rewrite history'
WHERE history_id = 9951;

-- TEST 4.6 [ERREUR ATTENDUE] : historique append-only, DELETE interdit.
DELETE FROM VerificationHistory WHERE history_id = 9951;

-- TEST 4.7 : signature valide d'une recommandation finalisee par son auteur.
INSERT INTO DigitalSignature
(signature_id, recommender_id, recommendation_id, algorithm,
 signature_value, signed_content_hash, verification_status)
VALUES
(9961, 9201, 9902, 'TEST-ALGORITHM', 'fake-signature-value',
 'fake-content-hash', 'PENDING');

-- TEST 4.8 [ERREUR ATTENDUE] : une signature ne peut pas etre modifiee.
UPDATE DigitalSignature
SET signature_value = 'modified'
WHERE signature_id = 9961;

-- TEST 4.9 [ERREUR ATTENDUE] : une signature ne peut pas etre supprimee.
DELETE FROM DigitalSignature WHERE signature_id = 9961;

-- TEST 4.10 [ERREUR ATTENDUE] : signature par un autre recommender
-- que l'auteur de la recommandation finalisee.
INSERT INTO DigitalSignature
(signature_id, recommender_id, recommendation_id, algorithm,
 signature_value, signed_content_hash)
VALUES
(9962, 999999, 9902, 'TEST-ALGORITHM', 'fake-signature',
 'fake-content-hash');

-- ------------------------------------------------------------
-- 5. SUPPRESSIONS ET PROTECTION DES DONNEES
-- ------------------------------------------------------------

-- TEST 5.1 [ERREUR ATTENDUE] : une recommandation finalisee ne peut pas
-- etre physiquement supprimee (trigger).
DELETE FROM Recommendation WHERE recommendation_id = 9902;

-- TEST 5.2 [ERREUR ATTENDUE] : un compte reference par d'autres donnees
-- ne peut pas etre supprime (FK ON DELETE RESTRICT).
DELETE FROM Student WHERE student_id = 9101;

-- TEST 5.3 [ERREUR ATTENDUE] : une verification cloturee ne peut pas
-- etre supprimee.
DELETE FROM Verification WHERE verification_id = 9601;

-- TEST 5.4 [ERREUR ATTENDUE] : transition de statut interdite
-- (ACTIVE directement vers ANONYMIZED).
UPDATE Student
SET status = 'ANONYMIZED',
    deletion_requested_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
    deleted_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
    anonymized_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE student_id = 9101;

-- TEST 5.5 : transition autorisee ACTIVE -> DELETION_PENDING.
UPDATE Student
SET status = 'DELETION_PENDING',
    deletion_requested_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE student_id = 9101;

-- ------------------------------------------------------------
-- 6. CONTROLE FINAL
-- ------------------------------------------------------------

PRAGMA integrity_check;
PRAGMA foreign_key_check;

SELECT 'Students' AS table_name, COUNT(*) AS test_rows FROM Student
WHERE student_id BETWEEN 9101 AND 9103
UNION ALL
SELECT 'Recommendations', COUNT(*) FROM Recommendation
WHERE recommendation_id IN (9901, 9902)
UNION ALL
SELECT 'Verifications', COUNT(*) FROM Verification
WHERE verification_id BETWEEN 9601 AND 9603
UNION ALL
SELECT 'Signatures', COUNT(*) FROM DigitalSignature
WHERE signature_id BETWEEN 9961 AND 9962;

-- Fin des tests.
-- Pour chaque ligne [ERREUR ATTENDUE] :
--   * erreur SQLite affichee = PASS
--   * aucune erreur et operation executee = FAIL
-- Pour les operations marquees "doit reussir" :
--   * aucune erreur = PASS
--   * erreur SQLite = FAIL
