from pathlib import Path

try:
    from ai.llm import call_llm
except ImportError:
    from llm import call_llm

VERSION_PROMPT = "dialogue_v3.txt"
MAX_REPONSES = 4      # réponses de l'élève avant le résumé
MAX_CORRECTIONS = 2   # corrections acceptées après le résumé
NEGATIFS = ("no", "non", "nope", "nah")

_PROMPT_BRUT = (
    Path(__file__).parent / "prompts" / VERSION_PROMPT
).read_text(encoding="utf-8")


def _config(lang):
    langue = "English" if lang == "en" else "français"
    bouton = "See my skills" if lang == "en" else "Voir mes compétences"
    prompt = _PROMPT_BRUT.replace("{lang}", lang).replace("{langue}", langue)
    return {
        "prompt": prompt,
        "resume": (
            "\n\nCONSIGNE POUR CE MESSAGE : "
            "si l'élève a décrit une action concrète qu'il fait LUI-MÊME, fais le résumé en deux phrases "
            "avec uniquement ses verbes, puis pose UNE seule question : « C'est bien ça ? ». "
            "Commence alors ton message par [RESUME]. "
            "Sinon (activité passive, réponses vagues), ne fais pas de résumé, n'écris pas [RESUME] : "
            "propose en une phrase 3 exemples d'activités qu'il pourrait raconter, avec une seule question. "
            f"Réponds en {langue}."
        ),
        "correction": (
            "\n\nCONSIGNE POUR CE MESSAGE : l'élève corrige ton résumé. "
            "Reformule le résumé avec ses corrections (commence par [RESUME]), "
            "puis pose UNE seule question : « C'est bien ça ? ». "
            f"Réponds en {langue}."
        ),
        "cloture": (
            "\n\nCONSIGNE POUR CE MESSAGE : la conversation se termine. "
            f"Remercie l'élève en une phrase et dis-lui de cliquer sur le bouton « {bouton} ». "
            "Ne pose aucune question et ne cite aucune compétence. "
            f"Réponds en {langue}."
        ),
    }


def nouvel_etat(lang):
    return {
        "lang": lang,
        "historique": [],
        "phase": "collecte",   # collecte -> confirmation -> fin
        "nb_reponses": 0,
        "nb_corrections": 0,
    }


def _est_negatif(texte):
    mots = texte.strip().lower().split()
    return bool(mots) and mots[0].strip(".,!?") in NEGATIFS


def traiter(etat, message):
    """Traite un message de l'élève. Retourne (réponse, conversation_terminée).
    Si l'IA est injoignable, une exception est levée et l'état n'est pas modifié."""
    c = _config(etat["lang"])
    historique = list(etat["historique"])
    historique.append({"role": "user", "content": message})
    phase, nb, corr = etat["phase"], etat["nb_reponses"], etat["nb_corrections"]
    demarrage = message == "[START]" and not etat["historique"]

    consigne = ""
    if demarrage:
        pass  # l'IA ouvre la conversation
    elif phase == "collecte":
        # une réponse détaillée (12 mots ou plus) compte double : on résume plus vite
        nb += 2 if len(message.split()) >= 12 else 1
        if nb >= MAX_REPONSES:
            consigne = c["resume"]
    elif phase == "confirmation":
        if _est_negatif(message) and corr < MAX_CORRECTIONS:
            consigne = c["correction"]
            corr += 1
        else:
            consigne = c["cloture"]
    else:  # fin
        consigne = c["cloture"]

    reponse = call_llm(c["prompt"] + consigne, historique)
    resume_fait = "[RESUME]" in reponse
    reponse = reponse.replace("[RESUME]", "").strip()
    historique.append({"role": "assistant", "content": reponse})

    if consigne == c["resume"]:
        if resume_fait:
            phase = "confirmation"
        else:
            nb = MAX_REPONSES - 1  # pas de résumé : on réessaie à la réponse suivante
    elif consigne == c["cloture"]:
        phase = "fin"
    elif resume_fait and phase == "collecte":
        phase = "confirmation"  # filet de sécurité si l'IA résume toute seule

    etat.update(historique=historique, phase=phase, nb_reponses=nb, nb_corrections=corr)
    return reponse, phase == "fin"