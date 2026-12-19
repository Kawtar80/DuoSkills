from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import CurrentUser, get_current_user, require_recommender
from app.schemas.common import Page, pagination
from app.schemas.recommendation import (
    RecommendationCreate,
    RecommendationDocumentLink,
    RecommendationOut,
    RecommendationUpdate,
)
from app.services import recommendations

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.get("", response_model=Page[RecommendationOut])
def list_recommendations(
    experience_id: int | None = None,
    status_filter: Literal["DRAFT", "FINALIZED"] | None = Query(None, alias="status"),
    page: tuple[int, int] = Depends(pagination),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recommenders: their own. Students: FINALIZED ones about their experiences."""
    limit, offset = page
    items, total = recommendations.list_for_user(db, user, experience_id, status_filter, limit, offset)
    return {"items": [recommendations.to_out(db, r) for r in items], "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=RecommendationOut, status_code=status.HTTP_201_CREATED)
def create_recommendation(body: RecommendationCreate, user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db)):
    rec = recommendations.create(db, user, body.experience_id, body.content, body.skill_ids)
    return recommendations.to_out(db, rec)


@router.get("/{recommendation_id}", response_model=RecommendationOut)
def get_recommendation(recommendation_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return recommendations.to_out(db, recommendations.get_visible_recommendation(db, user, recommendation_id))


@router.patch("/{recommendation_id}", response_model=RecommendationOut)
def update_recommendation(
    recommendation_id: int, body: RecommendationUpdate,
    user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db),
):
    rec = recommendations.update(db, user, recommendation_id, body.model_dump(exclude_unset=True))
    return recommendations.to_out(db, rec)


@router.delete("/{recommendation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recommendation(recommendation_id: int, user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db)):
    recommendations.delete_draft(db, user, recommendation_id)


@router.post("/{recommendation_id}/documents", response_model=RecommendationOut, status_code=status.HTTP_201_CREATED)
def attach_document(
    recommendation_id: int, body: RecommendationDocumentLink,
    user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db),
):
    rec = recommendations.attach_document(db, user, recommendation_id, body.document_id)
    return recommendations.to_out(db, rec)


@router.post("/{recommendation_id}/finalize", response_model=RecommendationOut)
def finalize_recommendation(recommendation_id: int, user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db)):
    """Finalize (requires at least one skill) and sign. Irreversible."""
    return recommendations.to_out(db, recommendations.finalize(db, user, recommendation_id))
