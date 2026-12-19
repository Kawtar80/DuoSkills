from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel

try:
    from ai.dialogue import nouvel_etat, traiter
except ImportError:
    from dialogue import nouvel_etat, traiter

router = APIRouter()
app = FastAPI()   # pour continuer à tester seul
app.include_router(router)
SESSIONS = {}  # provisoire : en mémoire, remplacé par la base de A plus tard


class ChatRequest(BaseModel):
    session_id: str
    message: str
    lang: str = "fr"


@router.post("/chat")
def chat(req: ChatRequest):
    lang = "en" if req.lang.lower().startswith("en") else "fr"
    etat = SESSIONS.get(req.session_id)
    if etat is None:
        etat = nouvel_etat(lang)
        SESSIONS[req.session_id] = etat
    try:
        reponse, fini = traiter(etat, req.message)
    except Exception:
        raise HTTPException(status_code=503, detail="IA indisponible, réessaie dans un instant.")
    return {"session_id": req.session_id, "reply": reponse, "finished": fini}