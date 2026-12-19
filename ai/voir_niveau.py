import json
from pathlib import Path

dossier = Path(__file__).parent
tests = {t["id"]: t for t in json.loads((dossier / "tests.json").read_text(encoding="utf-8"))}
resultats = json.loads((dossier / "resultats_extraction.json").read_text(encoding="utf-8"))

for r in resultats:
    print(f"\n{r['id']} : {tests[r['id']]['recit']}")
    for skill_id, niveau in r.get("niveaux", {}).items():
        print(f"     {skill_id} -> niveau {niveau}")