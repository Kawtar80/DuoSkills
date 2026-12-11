#Ce fichier servira à centraliser les imports de tous nos modèles SQLAlchemy.

from app.models.student import Student
from app.models.skill import Skill
from app.models.recommender import Recommender
from app.models.experience import Experience
from app.models.student_skill import StudentSkill
from app.models.experience_skill import ExperienceSkill
from app.models.evidence import Evidence
from app.models.document import Document
from app.models.recommendation import Recommendation
from app.models.recommendation_document import RecommendationDocument
from app.models.recommendation_skill import RecommendationSkill
from app.models.verification import Verification
from app.models.verification_evidence import VerificationEvidence
from app.models.justification import Justification
from app.models.justification_document import JustificationDocument
from app.models.verification_justification import VerificationJustification
from app.models.verification_evidence_justification import VerificationEvidenceJustification
from app.models.verification_history import VerificationHistory
from app.models.digital_signature import DigitalSignature