import os
import json
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq, BadRequestError

# Cherche le .env à la racine du projet ET dans ai/, quel que soit le dossier de lancement
_DOSSIER_AI = Path(__file__).resolve().parent
load_dotenv(_DOSSIER_AI.parent / ".env", encoding="utf-8-sig")
load_dotenv(_DOSSIER_AI / ".env", encoding="utf-8-sig")

_CLE = os.getenv("GROQ_API_KEY")
if not _CLE:
    raise RuntimeError(
        "GROQ_API_KEY introuvable. Vérifie que .env contient une ligne GROQ_API_KEY=... "
        "et qu'il est à la racine du projet ou dans ai/."
    )

client = Groq(api_key=_CLE, timeout=30, max_retries=3)

MODELE = "openai/gpt-oss-20b"
MODELE_SECOURS = "openai/gpt-oss-120b"


def _recuperer_texte(erreur):
    """Récupère la réponse quand le modèle l'a emballée comme un appel d'outil."""
    try:
        corps = erreur.body
        if isinstance(corps, dict):
            corps = corps.get("error", corps)
        generation = json.loads(corps["failed_generation"])
        arguments = generation.get("arguments", {})
        # on prend le premier texte trouvé, quel que soit le nom du champ
        for valeur in arguments.values():
            if isinstance(valeur, str) and valeur.strip():
                return valeur
    except Exception:
        pass
    return None


def _appeler(modele, prompt_systeme, messages):
    reponse = client.chat.completions.create(
        model=modele,
        messages=[{"role": "system", "content": prompt_systeme}] + messages,
        max_tokens=2000,
    )
    return reponse.choices[0].message.content


def call_llm(prompt_systeme, messages):
    derniere_erreur = None
    for modele in (MODELE, MODELE, MODELE_SECOURS):
        try:
            return _appeler(modele, prompt_systeme, messages)
        except BadRequestError as e:
            texte = _recuperer_texte(e)
            if texte:
                return texte
            derniere_erreur = e
    raise derniere_erreur