# Diagnostic CP-SAT : mesure séparément l'import, la construction et la résolution.
# Usage : python -u resolve/diag_cpsat.py small_01 10 [nombre_de_threads]

import sys
import time
from pathlib import Path

from instance import Instance
from greedy import glouton
from metrics import criteres

nom = sys.argv[1] if len(sys.argv) > 1 else "small_01"
limite = float(sys.argv[2]) if len(sys.argv) > 2 else 10
threads = int(sys.argv[3]) if len(sys.argv) > 3 else 1
racine = Path(__file__).resolve().parent.parent

t = time.perf_counter()
from ortools.sat.python import cp_model
import ortools
print(f"import OR-Tools {ortools.__version__} : {time.perf_counter() - t:.2f} s")

from cpsat import construire_modele, donner_indice, lire_solution

inst = Instance(racine / "data" / f"{nom}.json")
t = time.perf_counter()
etat, echecs = glouton(inst)
print(f"glouton : {time.perf_counter() - t:.2f} s, critères {criteres(etat)}")

t = time.perf_counter()
modele, variables = construire_modele(inst, cp_model)
donner_indice(modele, variables, inst, etat)
print(f"construction du modèle : {time.perf_counter() - t:.2f} s")

solveur = cp_model.CpSolver()
solveur.parameters.max_time_in_seconds = limite
solveur.parameters.num_workers = threads
solveur.parameters.random_seed = 0
t = time.perf_counter()
statut = solveur.solve(modele)
print(f"résolution : {time.perf_counter() - t:.2f} s (limite {limite} s, {threads} thread(s))")
print(f"statut : {solveur.status_name(statut)}")
if statut in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    print(f"objectif : {solveur.objective_value:.0f}, borne inférieure : {solveur.best_objective_bound:.0f}")
    print(f"critères de la solution : {criteres(lire_solution(solveur, variables, inst))}")
print()
print(solveur.response_stats())
