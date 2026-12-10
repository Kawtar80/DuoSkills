from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import get_db


app=FastAPI(
    title ="DuoSkills API" ,
    description="API backend du projet DuoSkills" ,
    version="1.0.0"
)

@app.get("/")
def home() :
    return{
    
        "message": "Bienvenue sur DuoSkills API " ,
        "status": "running"
}

@app.get("/db-check")
def db_check(db : Session = Depends(get_db)) :
    result = db.execute(text("SELECT 1"))
    return{
            "message": "Session de base de données créée avec succès",
            "result" : result.scalar()

    }

