from fastapi import FastAPI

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