# Calcul des cinq critères de qualité directement depuis l'état .
# Les valeurs officielles restent celles du validateur ; ce module sert à guider la recherche.

from collections import defaultdict

from checker import presents

NOMS = ("teacher_presence_days", "teacher_idle_slots", "teacher_load_range",
        "supervisor_group_breaks", "distinct_jury_pairs")


def criteres(etat):
    """Renvoie le vecteur des cinq critères, dans l'ordre du sujet."""
    inst = etat.inst
    charge = {t: 0 for t in inst.enseignants}     # tous les enseignants, même inutilisés
    creneaux_ens = defaultdict(list)              # (t, jour) -> créneaux occupés
    creneaux_sup_pre = defaultdict(set)           # (encadrant, jour) -> créneaux distincts
    file_salle = defaultdict(list)                # (jour, salle) -> [(créneau, étudiant)]
    couples = set()

    for (e, phase), (p, x, (jour, creneau), salle) in etat.seances.items():
        for t in presents(inst, e, phase, p, x):
            charge[t] += 1
            creneaux_ens[(t, jour)].append(creneau)
        if phase == "predefence":
            couples.add((p, x))
            creneaux_sup_pre[(inst.encadrant[e], jour)].add(creneau)
        else:
            file_salle[(jour, salle)].append((creneau, e))

    # 1. Jours de présence : nombre de couples (enseignant, jour) occupés
    presence = len(creneaux_ens)

    # 2. Créneaux d'attente : dernier - premier + 1 - nombre de séances, par (enseignant, jour)
    attente = sum(max(c) - min(c) + 1 - len(c) for c in creneaux_ens.values())

    # 3. Écart de charge
    ecart = max(charge.values()) - min(charge.values())

    # 4. Ruptures de groupes par encadrant
    groupes = defaultdict(int)                    # (encadrant, phase) -> nombre de groupes
    for (sup, jour), creneaux in creneaux_sup_pre.items():
        precedent = None
        for c in sorted(creneaux):
            if precedent is None or c != precedent + 1:
                groupes[(sup, "predefence")] += 1
            precedent = c
    for (jour, salle), file in file_salle.items():
        precedent = None                          # (encadrant, créneau attendu ensuite)
        for creneau, e in sorted(file):
            sup = inst.encadrant[e]
            if precedent is None or precedent != (sup, creneau):
                groupes[(sup, "final")] += 1
            precedent = (sup, creneau + 1)
    ruptures = sum(n - 1 for n in groupes.values())

    # 5. Couples de jury distincts (comptés sur les pré-soutenances)
    paires = len(couples)

    return (presence, attente, ecart, ruptures, paires)


def cout(vecteur, poids):
    """Somme pondérée des critères. poids : tuple de 5 nombres, dans l'ordre du sujet."""
    return sum(w * v for w, v in zip(poids, vecteur))
