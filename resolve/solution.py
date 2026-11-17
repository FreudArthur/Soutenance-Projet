# Export d'un planning au format du sujet et validation par le validateur officiel.

import json
import sys
from pathlib import Path
from instance import Instance
from greedy import glouton

# Rendre validator.py (dans le dossier parent) importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validator


def vers_dict(etat):
    """Convertit l'état en dictionnaire au format solution.schema.json."""
    sessions = []
    for (e, phase), (p, x, moment, salle) in sorted(etat.seances.items()):
        jour, creneau = moment
        sessions.append({
            "student_id": e,
            "phase": phase,
            "day": jour,
            "slot": creneau,
            "room_id": salle,            # None en pré -> null dans le JSON
            "president_id": p,
            "examiner_id": x,
        })
    return {"schema_version": "4.0", "instance_id": etat.inst.id, "sessions": sessions}


def exporter(etat, chemin):
    """Écrit le planning dans un fichier JSON."""
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(vers_dict(etat), f, indent=2, ensure_ascii=False)


def valider(chemin_instance, chemin_solution):
    """Relit les deux fichiers et renvoie le résultat du validateur :
    {"valid": bool, "errors": [...], "metrics": {...} ou None}"""
    instance = validator.load_json(chemin_instance)
    solution = validator.load_json(chemin_solution)
    return validator.validate_solution(instance, solution)

if __name__ == "__main__":
    for nom in ["small_01", "medium_03", "large_01"]:
        chemin_inst = f"data/{nom}.json"
        inst = Instance(chemin_inst)
        etat, echecs = glouton(inst)

        chemin_sol = f"resultats/glouton/{nom}.json"
        exporter(etat, chemin_sol)
        r = valider(chemin_inst, chemin_sol)

        print(nom, "valide" if r["valid"] else "INVALIDE", r["errors"][:3])
        if r["valid"]:
            m = r["metrics"]
            print("   ", [m[k] for k in ("teacher_presence_days", "teacher_idle_slots", "teacher_load_range", "supervisor_group_breaks","distinct_jury_pairs")])