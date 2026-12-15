from fastapi import Depends, FastAPI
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

for module in (auth, skills, experiences, evidences, verifications, documents, recommendations, signatures):
    app.include_router(module.router)


@app.get("/", tags=["Health"])
def home():
    return {"message": "Bienvenue sur DuoSkills API ", "status": "running"}


@app.get("/db-check", tags=["Health"])
def db_check(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1"))
    return {"message": "Session de base de données créée avec succès", "result": result.scalar()}
