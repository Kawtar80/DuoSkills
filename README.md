# DuoSkills.:

Platform helping high school and university students identify, document and
get verified the skills they gain outside traditional transcripts.

- **Backend** (FastAPI + SQLite): see [backend/README.md](backend/README.md)
- **Frontend**: `frontend/`

Quick start (backend, Ubuntu):

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.exemple .env   # then put random secrets in it (see backend/README.md)
uvicorn app.main:app --reload    # http://127.0.0.1:8000/docs
pytest
```
