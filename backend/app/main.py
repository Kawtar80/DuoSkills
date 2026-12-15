from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import (
    auth,
    documents,
    evidences,
    experiences,
    recommendations,
    signatures,
    skills,
    verifications,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import register_error_handlers

app = FastAPI(
    title="DuoSkills API",
    description=(
        "API backend du projet DuoSkills.\n\n"
        "1. Register (`/auth/register/student` or `/auth/register/recommender`)\n"
        "2. Login (`/auth/login`) and copy `access_token`\n"
        "3. Click **Authorize** and paste the token"
    ),
    version="1.0.0",
)

register_error_handlers(app)

# CORS (audit fix H3): only the exact origins listed in CORS_ALLOWED_ORIGINS.
# allow_credentials stays False: the API uses bearer tokens in the
# Authorization header, not cookies, so browsers need no credentials mode.
if settings.cors_allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Content-SHA256"],
    )

for module in (auth, skills, experiences, evidences, verifications, documents, recommendations, signatures):
    app.include_router(module.router)


@app.get("/", tags=["Health"])
def home():
    return {"message": "Bienvenue sur DuoSkills API ", "status": "running"}


@app.get("/db-check", tags=["Health"])
def db_check(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1"))
    return {"message": "Session de base de données créée avec succès", "result": result.scalar()}
