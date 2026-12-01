# Campagne d'expérimentation : exécute les méthodes sur les instances,
# exporte et valide chaque solution, et ajoute une ligne par exécution dans le CSV.
#
# Usage (depuis la racine du projet ou depuis resolve/) :
#   python resolve/run.py                         -> campagne complète (glouton + recuit, 30 instances)
#   python resolve/run.py --methodes glouton      -> glouton seul
#   python resolve/run.py --instances small_01 medium_03 --graines 0 --limite 10   -> essai rapide
#   python resolve/run.py --methodes cpsat        -> CP-SAT seul (déterministe, une exécution par instance)
#
# Une exécution déjà présente dans le CSV est sautée : on peut relancer après une interruption.

import argparse
import csv
import json
import os
import platform
import sys
import time
from pathlib import Path

from instance import Instance
from greedy import glouton
from recuit import recuit, POIDS
from metrics import NOMS
from solution import exporter, valider

RACINE = Path(__file__).resolve().parent.parent
COLONNES = ["instance_id", "method", "seed", "build_seconds", "search_seconds",
            "total_seconds", "first_feasible_seconds", "stop_status", "valid",
            *NOMS, "solution_file", "validation_file"]
MARGE = 0.5          # secondes gardées en réserve sous la limite


def une_execution(nom, methode, graine, limite, dossier):
    """Exécute une méthode sur une instance et renvoie la ligne du CSV (dict)."""
    ligne = {"instance_id": nom, "method": methode,
             "seed": graine if methode == "recuit" else ""}       # glouton et cpsat : une seule exécution
    chemin_inst = RACINE / "data" / f"{nom}.json"
    sol = dossier / methode / (f"{nom}_s{graine}" if methode == "recuit" else nom)
    chemin_sol = sol.with_suffix(".json")
    chemin_val = sol.parent / f"{sol.name}.validation.json"

    # ---------- Résolution : tout ce qui suit compte dans le budget ----------
    debut = time.perf_counter()
    try:
        inst = Instance(chemin_inst)               # lecture + précalcul des domaines (compté, par prudence)
        t_build = time.perf_counter() - debut

        etat, echecs = glouton(inst)               # solution initiale, comptée aussi pour le recuit
        t_glouton = time.perf_counter() - debut

        if echecs:
            statut = "no_solution"
            premier = ""
        elif methode == "glouton":
            statut = "completed"
            premier = round(t_glouton, 3)
        elif methode == "recuit":
            premier = round(t_glouton, 3)
            reste = limite - MARGE - t_glouton
            if reste > 0:
                etat, _ = recuit(inst, etat, graine, reste)
            statut = "time_limit"
        else:                                      # cpsat
            from cpsat import resoudre_cpsat       # importé seulement si on s'en sert
            premier = round(t_glouton, 3)
            etat, statut = resoudre_cpsat(inst, etat, limite - MARGE - t_glouton, graine=0)
        t_total = time.perf_counter() - debut
    except Exception as err:                       # une erreur reste visible dans les résultats
        t_total = time.perf_counter() - debut
        ligne.update({"build_seconds": "", "search_seconds": "",
                      "total_seconds": round(t_total, 3), "first_feasible_seconds": "",
                      "stop_status": f"error: {err}", "valid": False,
                      "solution_file": "", "validation_file": ""})
        return ligne
    # ---------- Fin du budget ----------

    if t_total > limite:
        statut = f"over_budget ({statut})"         # on garde le statut d'origine pour l'analyse

    ligne.update({"build_seconds": round(t_build, 3),
                  "search_seconds": round(t_total - t_build, 3),
                  "total_seconds": round(t_total, 3),
                  "first_feasible_seconds": premier,
                  "stop_status": statut})

    # Export et validation, hors budget. On exporte même un planning incomplet :
    # le validateur le déclarera invalide, et l'échec reste visible.
    exporter(etat, chemin_sol)
    r = valider(chemin_inst, chemin_sol)
    with open(chemin_val, "w", encoding="utf-8") as f:
        json.dump(r, f, indent=2, ensure_ascii=False)

    ligne["valid"] = r["valid"]
    for k in NOMS:
        ligne[k] = r["metrics"][k] if r["valid"] else ""
    ligne["solution_file"] = chemin_sol.relative_to(RACINE).as_posix()
    ligne["validation_file"] = chemin_val.relative_to(RACINE).as_posix()
    return ligne


def deja_faites(chemin_csv):
    """Exécutions déjà présentes dans le CSV : (instance, méthode, graine)."""
    if not chemin_csv.exists():
        return set()
    with open(chemin_csv, encoding="utf-8") as f:
        return {(l["instance_id"], l["method"], l["seed"]) for l in csv.DictReader(f)}


def noter_configuration(dossier, args):
    """Enregistre la machine et les paramètres, exigés par le protocole."""
    conf = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "systeme": platform.platform(),
        "processeur": platform.processor() or platform.machine(),
        "coeurs_logiques": os.cpu_count(),
        "python": sys.version.split()[0],
        "threads": 1,
        "limite_secondes": args.limite,
        "marge_secondes": MARGE,
        "poids_recuit": POIDS,
        "poids_cpsat": "5, 3, 2, -, 1 (ruptures de groupes non modélisées)",
        "graines": args.graines,
        "methodes": args.methodes,
    }
    # Ne jamais écraser la configuration d'un lancement précédent
    chemin = dossier / "configuration.json"
    if chemin.exists():
        chemin = dossier / f"configuration_{'-'.join(args.methodes)}_{time.strftime('%H%M%S')}.json"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(conf, f, indent=2, ensure_ascii=False)


def main():
    toutes = [f"{t}_{k:02d}" for t in ("small", "medium", "large") for k in range(1, 11)]
    p = argparse.ArgumentParser(description="Campagne d'expérimentation")
    p.add_argument("--instances", nargs="+", default=toutes)
    p.add_argument("--methodes", nargs="+", default=["glouton", "recuit"],
                   choices=["glouton", "recuit", "cpsat"])
    p.add_argument("--graines", nargs="+", type=int, default=[0, 1, 2, 3, 4])
    p.add_argument("--limite", type=float, default=60.0)
    p.add_argument("--sortie", default="resultats")
    args = p.parse_args()

    # Charger OR-Tools une seule fois, avant tout chronomètre : c'est le chargement
    # d'une bibliothèque (4 à 5 s sous Windows), pas de la résolution.
    if "cpsat" in args.methodes:
        t0 = time.perf_counter()
        from ortools.sat.python import cp_model    # noqa: F401
        print(f"OR-Tools chargé en {time.perf_counter() - t0:.1f} s (hors budget)")

    dossier = RACINE / args.sortie
    dossier.mkdir(parents=True, exist_ok=True)
    chemin_csv = dossier / "resultats.csv"
    noter_configuration(dossier, args)

    # Liste des exécutions à faire
    a_faire = []
    for nom in args.instances:
        for m in args.methodes:
            for g in (args.graines if m == "recuit" else [None]):
                a_faire.append((nom, m, g))
    faites = deja_faites(chemin_csv)
    a_faire = [(n, m, g) for n, m, g in a_faire
               if (n, m, "" if g is None else str(g)) not in faites]

    print(f"{len(a_faire)} exécutions à faire, sortie : {chemin_csv}")
    nouveau = not chemin_csv.exists()
    with open(chemin_csv, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES)
        if nouveau:
            ecrivain.writeheader()
        for i, (nom, m, g) in enumerate(a_faire, 1):
            ligne = une_execution(nom, m, g, args.limite, dossier)
            ecrivain.writerow(ligne)
            f.flush()                              # chaque ligne est sauvée tout de suite
            crit = tuple(ligne[k] for k in NOMS) if ligne["valid"] else "-"
            print(f"[{i}/{len(a_faire)}] {nom} {m} {'' if g is None else 'g' + str(g)} "
                  f"{ligne['stop_status']} valide={ligne['valid']} {ligne['total_seconds']}s {crit}")


if __name__ == "__main__":
    main()
