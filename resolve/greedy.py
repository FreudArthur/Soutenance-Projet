# Algo glouton

from instance import Instance
from checker import Etat, peut_placer, placer


def ordre_etudiants(inst):
    """Étudiants triés du plus contraint au moins contraint."""
    def cle(e):
        return (
            not inst.admissible[e],              # False (admissible) passe avant True
            len(inst.moments_fin.get(e, [])),
            len(inst.jurys[e]),
            len(inst.moments_pre[e]),
            e,
        )
    return sorted(inst.etudiants, key=cle)

def chercher_pre(etat, e, p, x):
    """Premier moment de pré-soutenance acceptable pour e avec le jury (p, x).
    Renvoie None si aucun."""
    for moment in etat.inst.moments_pre[e]:
        if peut_placer(etat, e, "predefence", p, x, moment):
            return moment
    return None

def chercher_finale(etat, e, p, x):
    """Premier (moment, salle) de finale acceptable pour e avec le jury (p, x).
    Renvoie None si aucun."""
    for moment in etat.inst.moments_fin[e]:
        for salle in etat.inst.salles:
            if peut_placer(etat, e, "final", p, x, moment, salle):
                return moment, salle
    return None


def charge(etat, t):
    """Nombre de séances déjà attribuées à l'enseignant t, tous jours confondus."""
    return sum(n for (ens, jour), n in etat.nb_ens.items() if ens == t)


def placer_etudiant(etat, e):
    """Essaie les jurys de e dans l'ordre et place ses séances avec le premier qui marche.
    Renvoie True si l'étudiant est placé, False sinon."""
    inst = etat.inst
    jurys_tries = sorted(
        inst.jurys[e],
        key=lambda px: (charge(etat, px[0]) + charge(etat, px[1]), px),
    )
    for p, x in jurys_tries:
        m = chercher_pre(etat, e, p, x)
        if m is None:
            continue                      # pas de pré possible avec ce jury

        if inst.admissible[e]:
            f = chercher_finale(etat, e, p, x)
            if f is None:
                continue                  # pré possible mais pas de finale : jury suivant

        # Les deux phases passent : on valide
        placer(etat, e, "predefence", p, x, m)
        if inst.admissible[e]:
            placer(etat, e, "final", p, x, f[0], f[1])
        return True

    return False                          # aucun jury ne marche


def glouton(inst):
    """Méthode de référence : construit un planning étudiant par étudiant.
    Renvoie l'état final et la liste des étudiants non placés."""
    etat = Etat(inst)
    echecs = []
    for e in ordre_etudiants(inst):
        if not placer_etudiant(etat, e):
            echecs.append(e)
    return etat, echecs


if __name__ == "__main__":
    import time
    for nom in ["small_01", "small_05", "medium_01", "large_01"]:
        inst = Instance(f"data/{nom}.json")
        t0 = time.perf_counter()
        etat, echecs = glouton(inst)
        duree = time.perf_counter() - t0
        print(f"{nom:<10} {len(etat.seances):>4} séances  "
              f"{len(echecs):>3} échecs  {duree:.2f} s  {echecs[:5]}")