"""Mesure la qualité de l'extraction sur les récits de tests.json.

Usage (depuis la racine du projet, environnement actif) :
    python ai/test_extraction.py            -> 10 récits par défaut
    python ai/test_extraction.py all        -> les 20 récits
    python ai/test_extraction.py fr01 en05  -> récits choisis
"""
import json
import sys
from pathlib import Path

try:
    from ai.extraction import extraire
except ImportError:
    from extraction import extraire
    
DOSSIER = Path(__file__).resolve().parent
PAR_DEFAUT = ["fr01", "fr03", "fr05", "fr06", "fr08", "en01", "en03", "en05", "en08", "en09"]

tests = json.loads((DOSSIER / "tests.json").read_text(encoding="utf-8"))
par_id = {t["id"]: t for t in tests}

args = sys.argv[1:]
if args == ["all"]:
    choix = [t["id"] for t in tests]
else:
    choix = args or PAR_DEFAUT

resultats = []
total_attendues = total_trouvees = total_communes = 0

for rid in choix:
    t = par_id[rid]
    attendues = set(t["attendues_ids"])
    try:
        sortie = extraire([{"role": "user", "content": t["recit"]}], t["langue"])
    except Exception as e:
        print(f"{rid} : ERREUR {type(e).__name__} : {e}")
        resultats.append({"id": rid, "erreur": str(e)})
        continue
    trouvees = {s["id"] for s in sortie["skills"]}
    communes = attendues & trouvees
    total_attendues += len(attendues)
    total_trouvees += len(trouvees)
    total_communes += len(communes)
    print(
        f"{rid:5} attendues={sorted(attendues)} trouvées={sorted(trouvees)} "
        f"bonnes={len(communes)}/{len(attendues)}"
    )
    resultats.append(
        {
            "id": rid,
            "attendues": sorted(attendues),
            "trouvees": sorted(trouvees),
            "niveaux": {s["id"]: s["level"] for s in sortie["skills"]},
            "rejetees": sortie["rejected"],
        }
    )

rappel = total_communes / total_attendues if total_attendues else 0
precision = total_communes / total_trouvees if total_trouvees else 0
print("\n--- Résultat ---")
print(f"Récits testés : {len(choix)}")
print(f"Rappel (compétences attendues retrouvées) : {total_communes}/{total_attendues} = {rappel:.0%}")
print(f"Précision (compétences trouvées qui étaient attendues) : {total_communes}/{total_trouvees} = {precision:.0%}")

(DOSSIER / "resultats_extraction.json").write_text(
    json.dumps(resultats, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("Détails enregistrés dans ai/resultats_extraction.json")
