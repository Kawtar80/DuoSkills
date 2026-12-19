"""Extraction des compétences à partir d'une conversation entre l'élève et l'IA.

Entrée : l'historique [{"role": "user"|"assistant", "content": "..."}] et la langue.
Sortie : {"skills": [...], "rejected": [...]} ; "skills" suit le contrat JSON de A.
"""
import json
import re
from pathlib import Path

try:
    from ai.llm import call_llm
except ImportError:
    from llm import call_llm

DOSSIER = Path(__file__).resolve().parent
VERSION_PROMPT = "extraction_v2.txt"
MAX_COMPETENCES = 5

_REFERENTIEL = json.loads((DOSSIER / "referentiel.json").read_text(encoding="utf-8"))
_PROMPT_BRUT = (DOSSIER / "prompts" / VERSION_PROMPT).read_text(encoding="utf-8")
_PAR_ID = {c["id"]: c for c in _REFERENTIEL["competences"]}


def _prompt(lang):
    langue = "English" if lang == "en" else "français"
    referentiel = "\n".join(
        f"- {c['id']} | {c['name']['fr']} / {c['name']['en']} : {c['definition']}. "
        f"Signes : {c['signes']}."
        for c in _REFERENTIEL["competences"]
    )
    echelle = "\n".join(f"{n} : {texte}" for n, texte in _REFERENTIEL["echelle"].items())
    return (
        _PROMPT_BRUT.replace("{referentiel}", referentiel)
        .replace("{echelle}", echelle)
        .replace("{langue}", langue)
    )


def _normaliser(texte):
    texte = texte.casefold().replace("\u2019", "'").replace("\u2018", "'")
    texte = re.sub(r"[^\w\s]", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def _lire_json(brut):
    """Extrait l'objet JSON d'une réponse, même entourée de texte ou de ```."""
    if not brut:
        return None
    debut, fin = brut.find("{"), brut.rfind("}")
    if debut == -1 or fin <= debut:
        return None
    try:
        return json.loads(brut[debut : fin + 1])
    except json.JSONDecodeError:
        return None


def _valider(data, messages_eleve, lang):
    texte_eleve = _normaliser(" ".join(messages_eleve))
    skills, rejetees, deja = [], [], set()
    for brut in data.get("skills", []):
        if not isinstance(brut, dict):
            continue
        sid = brut.get("id")
        niveau = brut.get("level")
        citation = _normaliser(str(brut.get("quote", "")))
        if sid not in _PAR_ID or sid in deja:
            rejetees.append({"id": sid, "raison": "identifiant inconnu ou en double"})
        elif not isinstance(niveau, int) or isinstance(niveau, bool) or not 1 <= niveau <= 5:
            rejetees.append({"id": sid, "raison": "niveau invalide"})
        elif not citation or citation not in texte_eleve:
            rejetees.append({"id": sid, "raison": "citation absente des messages de l'élève"})
        elif len(skills) >= MAX_COMPETENCES:
            rejetees.append({"id": sid, "raison": "plus de 5 compétences"})
        else:
            deja.add(sid)
            skills.append(
                {
                    "id": sid,
                    "name": _PAR_ID[sid]["name"][lang],
                    "level": niveau,
                    "confidence_score": None,
                    "evidence": [
                        {
                            "id": "evidence_001",
                            "description": str(brut.get("description", "")).strip(),
                            "quote": str(brut.get("quote", "")).strip(),
                            "source": "self_reported",
                            "verification_status": "not_submitted",
                        }
                    ],
                }
            )
    return {"skills": skills, "rejected": rejetees}


def extraire(historique, lang="fr"):
    lang = "en" if str(lang).lower().startswith("en") else "fr"
    echanges = [m for m in historique if m["content"].strip() != "[START]"]
    messages_eleve = [m["content"] for m in echanges if m["role"] == "user"]
    if not messages_eleve:
        return {"skills": [], "rejected": []}

    transcript = "\n".join(
        ("ÉLÈVE : " if m["role"] == "user" else "GUIDE : ") + m["content"] for m in echanges
    )
    consigne = [{"role": "user", "content": "Conversation à analyser :\n\n" + transcript}]

    data = None
    for _ in range(2):  # une seconde chance si le JSON est mal formé
        data = _lire_json(call_llm(_prompt(lang), consigne))
        if isinstance(data, dict):
            break
    if not isinstance(data, dict):
        raise ValueError("L'IA n'a pas renvoyé un JSON lisible.")
    return _valider(data, messages_eleve, lang)
