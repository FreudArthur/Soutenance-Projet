# Recuit simulé : part du planning du glouton et l'améliore par petits mouvements,
# en restant toujours valide. Garde le meilleur planning rencontré.

import math
import random
import time

from checker import Etat, peut_placer, placer, retirer
from metrics import criteres, cout

# Poids PROVISOIRES de la somme pondérée, dans l'ordre du sujet :
# (presence_days, idle_slots, load_range, group_breaks, jury_pairs)
# Priorité aux jours de présence et aux créneaux d'attente. À revoir (questions_ouvertes.md).
POIDS = (5, 3, 2, 1, 1)


# Les mouvements 
# Chaque mouvement modifie l'état et renvoie une fonction "annuler" qui le remet
# exactement comme avant, ou None si le mouvement est impossible (rien n'a changé).

def deplacer_pre(etat, rng, e):
    """Déplace la pré-soutenance de e vers un autre moment, même jury."""
    p, x, ancien, _ = etat.seances[(e, "predefence")]
    nouveau = rng.choice(etat.inst.moments_pre[e])
    if nouveau == ancien:
        return None
    retirer(etat, e, "predefence")
    if peut_placer(etat, e, "predefence", p, x, nouveau):
        placer(etat, e, "predefence", p, x, nouveau)
        def annuler():
            retirer(etat, e, "predefence")
            placer(etat, e, "predefence", p, x, ancien)
        return annuler
    placer(etat, e, "predefence", p, x, ancien)
    return None


def deplacer_finale(etat, rng, e):
    """Déplace la finale de e vers un autre (moment, salle), même jury."""
    p, x, ancien, ancienne_salle = etat.seances[(e, "final")]
    nouveau = rng.choice(etat.inst.moments_fin[e])
    salle = rng.choice(etat.inst.salles)
    if (nouveau, salle) == (ancien, ancienne_salle):
        return None
    retirer(etat, e, "final")
    if peut_placer(etat, e, "final", p, x, nouveau, salle):
        placer(etat, e, "final", p, x, nouveau, salle)
        def annuler():
            retirer(etat, e, "final")
            placer(etat, e, "final", p, x, ancien, ancienne_salle)
        return annuler
    placer(etat, e, "final", p, x, ancien, ancienne_salle)
    return None


def changer_jury(etat, rng, e):
    """Donne à e un autre jury, aux mêmes moments (et même salle en finale).
    Les deux phases changent ensemble : la continuité est préservée."""
    inst = etat.inst
    p, x, m_pre, _ = etat.seances[(e, "predefence")]
    np_, nx = rng.choice(inst.jurys[e])
    if (np_, nx) == (p, x):
        return None
    adm = inst.admissible[e]
    if adm:
        _, _, m_fin, salle = etat.seances[(e, "final")]

    retirer(etat, e, "predefence")
    if adm:
        retirer(etat, e, "final")

    ok = peut_placer(etat, e, "predefence", np_, nx, m_pre)
    if ok and adm:
        ok = peut_placer(etat, e, "final", np_, nx, m_fin, salle)

    if not ok:
        placer(etat, e, "predefence", p, x, m_pre)
        if adm:
            placer(etat, e, "final", p, x, m_fin, salle)
        return None

    placer(etat, e, "predefence", np_, nx, m_pre)
    if adm:
        placer(etat, e, "final", np_, nx, m_fin, salle)

    def annuler():
        retirer(etat, e, "predefence")
        placer(etat, e, "predefence", p, x, m_pre)
        if adm:
            retirer(etat, e, "final")
            placer(etat, e, "final", p, x, m_fin, salle)
    return annuler


def mouvement_aleatoire(etat, rng):
    """Tire un étudiant et un type de mouvement au hasard."""
    inst = etat.inst
    e = rng.choice(inst.etudiants)
    r = rng.random()
    if r < 0.4:
        return deplacer_pre(etat, rng, e)
    if r < 0.8 and inst.admissible[e]:
        return deplacer_finale(etat, rng, e)
    return changer_jury(etat, rng, e)


# ---------- Le recuit ----------

def recuit(inst, etat_initial, graine, limite_s, t_depart=None,
           t_fin=0.05, poids=POIDS, trace=None):
    """Améliore etat_initial jusqu'à limite_s secondes.
    Renvoie (meilleur_etat, statistiques).
    trace : liste optionnelle ; chaque nouveau record y est ajouté sous la forme
    (secondes depuis le début du recuit, coût, vecteur des critères)."""
    rng = random.Random(graine)
    etat = etat_initial
    debut = time.perf_counter()

    cout_courant = cout(criteres(etat), poids)
    meilleur_cout = cout_courant
    meilleures_seances = dict(etat.seances)

    # Température de départ : une fraction du coût initial (paramètre à régler)
    if t_depart is None:
        t_depart = max(1.0, 0.01 * cout_courant)

    iterations = acceptes = ameliorations = 0
    while True:
        ecoule = time.perf_counter() - debut
        if ecoule >= limite_s:
            break
        # Refroidissement géométrique en fonction du temps écoulé
        temperature = t_depart * (t_fin / t_depart) ** (ecoule / limite_s)

        annuler = mouvement_aleatoire(etat, rng)
        iterations += 1
        if annuler is None:
            continue                          # mouvement impossible, l'état n'a pas changé

        nouveau_cout = cout(criteres(etat), poids)
        delta = nouveau_cout - cout_courant
        if delta <= 0 or rng.random() < math.exp(-delta / temperature):
            cout_courant = nouveau_cout
            acceptes += 1
            if cout_courant < meilleur_cout:
                meilleur_cout = cout_courant
                meilleures_seances = dict(etat.seances)
                ameliorations += 1
                if trace is not None:
                    trace.append((time.perf_counter() - debut, meilleur_cout, criteres(etat)))
        else:
            annuler()

    # Reconstruire l'état du meilleur planning rencontré
    meilleur = Etat(inst)
    for (e, phase), (p, x, moment, salle) in meilleures_seances.items():
        placer(meilleur, e, phase, p, x, moment, salle)

    stats = {"iterations": iterations, "acceptes": acceptes,
             "ameliorations": ameliorations, "cout_final": meilleur_cout,
             "t_depart": t_depart}
    return meilleur, stats


if __name__ == "__main__":
    # Usage : python resolve/recuit.py [instance] [graine] [secondes]
    # Exemple : python resolve/recuit.py small_01 0 10
    import sys
    from pathlib import Path

    from instance import Instance
    from greedy import glouton
    from metrics import NOMS
    from solution import exporter, valider

    racine = Path(__file__).resolve().parent.parent      # dossier du projet
    nom = sys.argv[1] if len(sys.argv) > 1 else "small_01"
    graine = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    limite = float(sys.argv[3]) if len(sys.argv) > 3 else 10

    chemin_inst = racine / "data" / f"{nom}.json"
    inst = Instance(chemin_inst)

    t0 = time.perf_counter()
    etat, echecs = glouton(inst)
    if echecs:
        raise SystemExit(f"glouton incomplet, recuit impossible : {echecs}")
    depart = criteres(etat)
    reste = limite - (time.perf_counter() - t0)       # le glouton compte dans le budget

    meilleur, stats = recuit(inst, etat, graine, reste)

    chemin_sol = racine / "resultats" / "recuit" / f"{nom}_s{graine}.json"
    exporter(meilleur, chemin_sol)
    r = valider(chemin_inst, chemin_sol)

    print(nom, "graine", graine, "valide" if r["valid"] else "INVALIDE", r["errors"][:3])
    print("  glouton :", depart, "coût", cout(depart, POIDS))
    if r["valid"]:
        fin = tuple(r["metrics"][k] for k in NOMS)
        print("  recuit  :", fin, "coût", cout(fin, POIDS))
    print("  ", stats)
