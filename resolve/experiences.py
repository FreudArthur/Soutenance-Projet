# Partie libre : trois expériences complémentaires à la campagne officielle.
#
#   python -u resolve/experiences.py cpsat  --instances small_01 medium_03 large_01 --duree 1200
#   python -u resolve/experiences.py recuit --instances small_01 medium_03 large_01 --duree 1200
#   python -u resolve/experiences.py poids  --instances small_01 medium_03 large_01 --graines 0 1 2
#
# 1. cpsat  : CP-SAT avec beaucoup plus de temps, en notant chaque solution trouvée.
# 2. recuit : la même chose pour le recuit, pour comparer les deux courbes.
# 3. poids  : le recuit (60 s) avec plusieurs jeux de poids, pour voir les compromis.
#
# Chaque commande écrit un CSV dans resultats/experiences/. Les trois peuvent tourner en
# parallèle, chacune dans son propre terminal : chacune n'utilise qu'un thread.

import argparse
import csv
import time
from pathlib import Path

from instance import Instance
from greedy import glouton
from metrics import criteres, cout, NOMS
from recuit import recuit, POIDS
from solution import exporter, valider

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "resultats" / "experiences"

JEUX_DE_POIDS = {
    "temps_perdu (5,3,2,1,1)": (5, 3, 2, 1, 1),     # celui de la campagne officielle
    "egal (1,1,1,1,1)": (1, 1, 1, 1, 1),
    "equite (5,3,10,1,1)": (5, 3, 10, 1, 1),
    "equite_forte (5,3,30,1,1)": (5, 3, 30, 1, 1),
}


def ouvrir_csv(nom, colonnes):
    SORTIE.mkdir(parents=True, exist_ok=True)
    chemin = SORTIE / nom
    nouveau = not chemin.exists()
    f = open(chemin, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=colonnes)
    if nouveau:
        w.writeheader()
    return f, w


def certifier(inst_nom, etat, suffixe):
    """Exporte le planning final et le fait valider : une expérience ne vaut que sur un planning valide."""
    chemin_sol = SORTIE / "plannings" / f"{inst_nom}_{suffixe}.json"
    exporter(etat, chemin_sol)
    r = valider(RACINE / "data" / f"{inst_nom}.json", chemin_sol)
    return r["valid"]


COLONNES_TRACE = ["instance_id", "method", "seconds", "cost", "cp_objective", "cp_bound", *NOMS]


def ligne_trace(nom, methode, t, crit, objectif="", borne=""):
    return {"instance_id": nom, "method": methode, "seconds": round(t, 3),
            "cost": cout(crit, POIDS), "cp_objective": objectif, "cp_bound": borne,
            **dict(zip(NOMS, crit))}


# ---------------- 1. CP-SAT avec beaucoup de temps ----------------

def experience_cpsat(noms, duree):
    from ortools.sat.python import cp_model
    from cpsat import construire_modele, donner_indice, lire_solution
    from checker import Etat, placer

    def lire(obj, nom_snake, nom_camel):
        """Compatibilité entre versions d'OR-Tools (propriété ou méthode)."""
        v = getattr(obj, nom_snake, None)
        if v is None:
            v = getattr(obj, nom_camel)
        return v() if callable(v) else v

    class Enregistreur(cp_model.CpSolverSolutionCallback):
        """Appelé par le solveur à chaque nouvelle solution : on note l'heure, l'objectif,
        la borne et les vrais critères du planning."""
        def __init__(self, inst, variables, t0, lignes, nom):
            super().__init__()
            self.inst, self.variables, self.t0, self.lignes, self.nom = inst, variables, t0, lignes, nom
            self.dernier = None

        def on_solution_callback(self):
            t = time.perf_counter() - self.t0
            etat = Etat(self.inst)
            y, a, b = self.variables["y"], self.variables["a"], self.variables["b"]
            val = lambda v: lire_bool(self, v)
            for e in self.inst.etudiants:
                k = next(k for k in range(len(self.inst.jurys[e])) if val(y[e, k]))
                p, x = self.inst.jurys[e][k]
                mo = next(m for m in self.inst.moments_pre[e] if val(a[e, m]))
                placer(etat, e, "predefence", p, x, mo)
            for (e, m, r), v in b.items():
                if val(v):
                    p, x, _, _ = etat.seances[(e, "predefence")]
                    placer(etat, e, "final", p, x, m, r)
            self.dernier = etat
            self.lignes.append(ligne_trace(self.nom, "cpsat", t, criteres(etat),
                                           lire(self, "objective_value", "ObjectiveValue"),
                                           lire(self, "best_objective_bound", "BestObjectiveBound")))
            print(f"   {t:8.1f} s  objectif {self.lignes[-1]['cp_objective']:.0f}  "
                  f"borne {self.lignes[-1]['cp_bound']:.0f}", flush=True)

    def lire_bool(cb, v):
        f = getattr(cb, "boolean_value", None) or getattr(cb, "BooleanValue")
        return f(v)

    f, w = ouvrir_csv("courbes_cpsat.csv", COLONNES_TRACE)
    for nom in noms:
        print(f"CP-SAT sur {nom}, {duree:.0f} s", flush=True)
        inst = Instance(RACINE / "data" / f"{nom}.json")
        t0 = time.perf_counter()
        etat0, _ = glouton(inst)
        lignes = [ligne_trace(nom, "glouton", time.perf_counter() - t0, criteres(etat0))]
        modele, variables = construire_modele(inst, cp_model)
        donner_indice(modele, variables, inst, etat0)
        print(f"   modèle construit en {time.perf_counter() - t0:.1f} s", flush=True)

        solveur = cp_model.CpSolver()
        solveur.parameters.max_time_in_seconds = max(1.0, duree - (time.perf_counter() - t0))
        solveur.parameters.num_workers = 1
        solveur.parameters.random_seed = 0
        cb = Enregistreur(inst, variables, t0, lignes, nom)
        statut = solveur.solve(modele, cb)
        t_fin = time.perf_counter() - t0

        # Point final : statut, et borne à la fin (elle a pu progresser après la dernière solution)
        nom_statut = solveur.status_name(statut)
        final = cb.dernier or etat0
        lignes.append(ligne_trace(nom, f"cpsat_fin_{nom_statut}", t_fin, criteres(final),
                                  lire(solveur, "objective_value", "ObjectiveValue") if cb.dernier else "",
                                  lire(solveur, "best_objective_bound", "BestObjectiveBound")))
        valide = certifier(nom, final, "cpsat_long")
        print(f"   fin : {nom_statut}, {t_fin:.0f} s, planning valide = {valide}", flush=True)
        w.writerows(lignes)
        f.flush()
    f.close()


# ---------------- 2. Recuit avec beaucoup de temps ----------------

def experience_recuit(noms, duree, graine):
    f, w = ouvrir_csv("courbes_recuit.csv", COLONNES_TRACE)
    for nom in noms:
        print(f"Recuit sur {nom}, {duree:.0f} s, graine {graine}", flush=True)
        inst = Instance(RACINE / "data" / f"{nom}.json")
        t0 = time.perf_counter()
        etat, _ = glouton(inst)
        t_glouton = time.perf_counter() - t0
        lignes = [ligne_trace(nom, "glouton", t_glouton, criteres(etat))]
        trace = []
        meilleur, stats = recuit(inst, etat, graine, duree - t_glouton, trace=trace)
        for t, _, crit in trace:
            lignes.append(ligne_trace(nom, "recuit", t_glouton + t, crit))
        lignes.append(ligne_trace(nom, "recuit_fin", time.perf_counter() - t0, criteres(meilleur)))
        valide = certifier(nom, meilleur, f"recuit_long_s{graine}")
        print(f"   {stats['iterations']} itérations, {len(trace)} records, "
              f"coût final {cout(criteres(meilleur), POIDS)}, planning valide = {valide}", flush=True)
        w.writerows(lignes)
        f.flush()
    f.close()


# ---------------- 3. Plusieurs jeux de poids ----------------

def experience_poids(noms, graines, duree):
    colonnes = ["instance_id", "weights", "seed", "valid", "cost_official", *NOMS]
    f, w = ouvrir_csv("poids.csv", colonnes)
    for nom in noms:
        inst = Instance(RACINE / "data" / f"{nom}.json")
        for etiquette, poids in JEUX_DE_POIDS.items():
            for g in graines:
                t0 = time.perf_counter()
                etat, _ = glouton(inst)
                meilleur, _ = recuit(inst, etat, g, duree - (time.perf_counter() - t0), poids=poids)
                crit = criteres(meilleur)
                valide = certifier(nom, meilleur, f"poids_{etiquette.split()[0]}_s{g}")
                w.writerow({"instance_id": nom, "weights": etiquette, "seed": g, "valid": valide,
                            "cost_official": cout(crit, POIDS), **dict(zip(NOMS, crit))})
                f.flush()
                print(f"{nom} {etiquette:<26} g{g}  {crit}  valide={valide}", flush=True)
    f.close()


def main():
    p = argparse.ArgumentParser(description="Expériences de la partie libre")
    p.add_argument("experience", choices=["cpsat", "recuit", "poids"])
    p.add_argument("--instances", nargs="+", default=["small_01", "medium_03", "large_01"])
    p.add_argument("--duree", type=float, default=None,
                   help="secondes par instance (défaut : 1200 pour cpsat/recuit, 60 pour poids)")
    p.add_argument("--graines", nargs="+", type=int, default=[0, 1, 2])
    a = p.parse_args()
    if a.experience == "cpsat":
        experience_cpsat(a.instances, a.duree or 1200)
    elif a.experience == "recuit":
        experience_recuit(a.instances, a.duree or 1200, a.graines[0])
    else:
        experience_poids(a.instances, a.graines, a.duree or 60)


if __name__ == "__main__":
    main()
