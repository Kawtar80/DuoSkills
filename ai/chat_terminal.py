from pathlib import Path
from llm import call_llm

lang = input("Langue (fr/en) : ").strip().lower()
lang = "en" if lang.startswith("en") else "fr"
langue = "English" if lang == "en" else "français"
BOUTON = "See my skills" if lang == "en" else "Voir mes compétences"

chemin = Path(__file__).parent / "prompts" / "dialogue_v3.txt"
prompt = (
    chemin.read_text(encoding="utf-8")
    .replace("{lang}", lang)
    .replace("{langue}", langue)
)

MAX_REPONSES = 4      # réponses de l'élève avant le résumé
MAX_CORRECTIONS = 2   # corrections acceptées après le résumé
NEGATIFS = ("no", "non", "nope", "nah")

CONSIGNE_RESUME = (
    "\n\nCONSIGNE POUR CE MESSAGE : "
    "si l'élève a décrit une action concrète qu'il fait LUI-MÊME, fais le résumé en deux phrases "
    "avec uniquement ses verbes, puis pose UNE seule question : « C'est bien ça ? ». "
    "Commence alors ton message par [RESUME]. "
    "Sinon (activité passive, réponses vagues), ne fais pas de résumé, n'écris pas [RESUME] : "
    "propose en une phrase 3 exemples d'activités qu'il pourrait raconter, avec une seule question. "
    f"Réponds en {langue}."
)
CONSIGNE_CORRECTION = (
    "\n\nCONSIGNE POUR CE MESSAGE : l'élève corrige ton résumé. "
    "Reformule le résumé avec ses corrections, puis pose UNE seule question : « C'est bien ça ? ». "
    f"Réponds en {langue}."
)
CONSIGNE_CLOTURE = (
    "\n\nCONSIGNE POUR CE MESSAGE : la conversation se termine. "
    f"Remercie l'élève en une phrase et dis-lui de cliquer sur le bouton « {BOUTON} ». "
    "Ne pose aucune question et ne cite aucune compétence. "
    f"Réponds en {langue}."
)

historique = [{"role": "user", "content": "[START]"}]


def repondre(consigne=""):
    """Retourne (succès, résumé_fait)."""
    try:
        reponse = call_llm(prompt + consigne, historique)
    except Exception as e:
        print("\n[Erreur]", type(e).__name__, ":", e, "\n")
        return False, False
    resume_fait = "[RESUME]" in reponse
    reponse = reponse.replace("[RESUME]", "").strip()
    historique.append({"role": "assistant", "content": reponse})
    print("\nIA :", reponse, "\n")
    return True, resume_fait


def est_negatif(texte):
    mots = texte.strip().lower().split()
    return bool(mots) and mots[0].strip(".,!?") in NEGATIFS


print("Tape 'quit' pour arrêter.")
repondre()  # c'est l'IA qui commence

phase = "collecte"  # collecte -> confirmation -> fin
nb_reponses = 0
nb_corrections = 0

while phase != "fin":
    message = input("Élève : ")
    if message.strip().lower() == "quit":
        break
    historique.append({"role": "user", "content": message})

    consigne = ""
    nb, corr = nb_reponses, nb_corrections
    if resume_fait and phase == "collecte" and consigne != CONSIGNE_RESUME:
        phase = "confirmation"

    if phase == "collecte":
        nb += 1
        if nb >= MAX_REPONSES:
            consigne = CONSIGNE_RESUME
    elif phase == "confirmation":
        if est_negatif(message) and corr < MAX_CORRECTIONS:
            consigne = CONSIGNE_CORRECTION
            corr += 1
        else:
            consigne = CONSIGNE_CLOTURE

    ok, resume_fait = repondre(consigne)
    if not ok:
        historique.pop()  # on retire le message pour pouvoir le renvoyer
        continue

    nb_reponses, nb_corrections = nb, corr
    if consigne == CONSIGNE_RESUME:
        if resume_fait:
            phase = "confirmation"
        else:
            nb_reponses = MAX_REPONSES - 1  # pas de résumé : on réessaie à la réponse suivante
    elif consigne == CONSIGNE_CLOTURE:
        phase = "fin"

if phase == "fin":
    print("--- Conversation terminée : le bouton « Voir mes compétences » s'affiche ---")