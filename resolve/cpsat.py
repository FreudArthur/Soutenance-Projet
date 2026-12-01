# Programmation par contraintes avec CP-SAT (Google OR-Tools).
# Le modèle reprend modelisation.md sous forme booléenne. Le planning du glouton
# sert d'indice (solution de départ) pour que le solveur parte d'un planning valide.
#
# Le critère supervisor_group_breaks n'est PAS modélisé (trop coûteux à exprimer) :
# il est seulement mesuré après coup par le validateur.

from collections import defaultdict

from checker import Etat, placer

# Mêmes poids que le recuit, sans le critère des ruptures de groupes
POIDS_CP = {"presence": 5, "attente": 3, "ecart": 2, "paires": 1}


def construire_modele(inst, cp_model):
    """Construit le modèle. Renvoie (modele, variables) où variables sert à l'indice
    et à la lecture de la solution."""
    m = cp_model.CpModel()
    S = 1 + max(c for d in (inst.dispo_ens, inst.dispo_etu, inst.dispo_salle)
                for dispo in d.values() for (_, c) in dispo)   # nombre de créneaux par jour

    y = {}          # (e, k) -> jury k de inst.jurys[e] choisi
    a = {}          # (e, moment) -> pré à ce moment
    b = {}          # (e, moment, salle) -> finale à ce moment dans cette salle
    w = {}          # (e, t, moment) -> t présent à la pré de e à ce moment
    wf = {}         # (e, t, moment) -> t (président ou examinateur) présent à la finale de e

    # Termes regroupés pour les contraintes globales
    presents_pre = defaultdict(list)    # (t, moment) -> booléens "t présent à ce moment"
    presents_fin = defaultdict(list)
    salle_moment = defaultdict(list)    # (r, moment) -> b
    salle_jour = defaultdict(list)      # (r, jour) -> b
    charge = defaultdict(list)          # t -> booléens de présence (hors rapporteur)
    charge_fixe = defaultdict(int)      # t -> nombre de finales comme rapporteur
    paire_utilisee = {}                 # (p, x) -> booléen

    for e in inst.etudiants:
        adm = inst.admissible[e]
        sup = inst.encadrant[e]
        jurys = inst.jurys[e]

        # --- Jury : exactement un couple (C1 et habilitations déjà dans le domaine)
        for k, (p, x) in enumerate(jurys):
            y[e, k] = m.new_bool_var(f"y_{e}_{k}")
            if (p, x) not in paire_utilisee:
                paire_utilisee[p, x] = m.new_bool_var(f"v_{p}_{x}")
            m.add_implication(y[e, k], paire_utilisee[p, x])
        m.add_exactly_one(y[e, k] for k in range(len(jurys)))

        # occ[t] = 1 si t est président ou examinateur de e (expression linéaire)
        occ = defaultdict(list)
        for k, (p, x) in enumerate(jurys):
            occ[p].append(y[e, k])
            occ[x].append(y[e, k])

        # --- Pré : exactement un moment
        for mo in inst.moments_pre[e]:
            a[e, mo] = m.new_bool_var(f"a_{e}_{mo[0]}_{mo[1]}")
        m.add_exactly_one(a[e, mo] for mo in inst.moments_pre[e])

        # Présence des membres du jury à la pré (C2 : seulement aux moments où ils sont disponibles)
        for t, termes in occ.items():
            possibles = [mo for mo in inst.moments_pre[e] if mo in inst.dispo_ens[t]]
            for mo in possibles:
                w[e, t, mo] = m.new_bool_var(f"w_{e}_{t}_{mo[0]}_{mo[1]}")
                m.add_implication(w[e, t, mo], a[e, mo])
                presents_pre[t, mo].append(w[e, t, mo])
                charge[t].append(w[e, t, mo])
            # t est présent à exactement un moment s'il fait partie du jury, sinon à aucun
            m.add(sum(w[e, t, mo] for mo in possibles) == sum(termes))

        if not adm:
            continue

        # --- Finale : exactement un (moment, salle), salle disponible (C4 dans le domaine)
        fin_moment = defaultdict(list)
        for mo in inst.moments_fin[e]:
            for r in inst.salles:
                if mo in inst.dispo_salle[r]:
                    b[e, mo, r] = m.new_bool_var(f"b_{e}_{mo[0]}_{mo[1]}_{r}")
                    fin_moment[mo].append(b[e, mo, r])
                    salle_moment[r, mo].append(b[e, mo, r])
                    salle_jour[r, mo[0]].append(b[e, mo, r])
        m.add_exactly_one(v for liste in fin_moment.values() for v in liste)

        # L'encadrant est présent à la finale, quel que soit le moment choisi
        charge_fixe[sup] += 1
        for mo, liste in fin_moment.items():
            presents_fin[sup, mo].extend(liste)

        # Présence du président et de l'examinateur à la finale (C2)
        for t, termes in occ.items():
            possibles = [mo for mo in fin_moment if mo in inst.dispo_ens[t]]
            for mo in possibles:
                wf[e, t, mo] = m.new_bool_var(f"wf_{e}_{t}_{mo[0]}_{mo[1]}")
                m.add(wf[e, t, mo] <= sum(fin_moment[mo]))
                presents_fin[t, mo].append(wf[e, t, mo])
                charge[t].append(wf[e, t, mo])
            m.add(sum(wf[e, t, mo] for mo in possibles) == sum(termes))

    # --- C3 : un enseignant à une seule séance par moment
    # --- C5 : une salle à une seule finale par moment
    # --- C6 : plafond journalier des enseignants, couplé au critère des jours de présence
    # --- C7 : plafond journalier des salles
    present = {}                        # (t, moment) -> booléen "t a une séance à ce moment"
    for dico in (presents_pre, presents_fin):
        for (t, mo), termes in dico.items():
            o = m.new_bool_var(f"o_{t}_{mo[0]}_{mo[1]}")
            m.add(sum(termes) == o)      # somme <= 1 (C3), et o la représente
            present[t, mo] = o
    for (r, mo), termes in salle_moment.items():
        m.add_at_most_one(termes)
    for (r, j), termes in salle_jour.items():
        m.add(sum(termes) <= inst.plafond_salle[r])

    par_jour = defaultdict(list)        # (t, jour) -> [(créneau, o)]
    for (t, (j, c)), o in present.items():
        par_jour[t, j].append((c, o))

    u, attentes = {}, []
    bornes = {}                         # (t, jour) -> (premier, dernier, attente)
    for (t, j), liste in par_jour.items():
        u[t, j] = m.new_bool_var(f"u_{t}_{j}")
        nb = sum(o for _, o in liste)
        m.add(nb <= inst.plafond_ens[t] * u[t, j])        # C6 + jour de présence
        # Créneaux d'attente : dernier - premier + 1 - nombre de séances, si t vient ce jour
        premier = m.new_int_var(0, S - 1, f"debut_{t}_{j}")
        dernier = m.new_int_var(0, S - 1, f"fin_{t}_{j}")
        for c, o in liste:
            m.add(premier <= c).only_enforce_if(o)
            m.add(dernier >= c).only_enforce_if(o)
        att = m.new_int_var(0, S, f"att_{t}_{j}")
        m.add(att >= dernier - premier + 1 - nb - S * (1 - u[t, j]))
        attentes.append(att)
        bornes[t, j] = (premier, dernier, att)

    # --- Écart de charge (tous les enseignants, même inutilisés)
    cmax = m.new_int_var(0, 10_000, "charge_max")
    cmin = m.new_int_var(0, 10_000, "charge_min")
    for t in inst.enseignants:
        total = sum(charge[t]) + charge_fixe[t]
        m.add(cmax >= total)
        m.add(cmin <= total)

    # --- Objectif
    presence = sum(u.values())
    attente = sum(attentes)
    paires = sum(paire_utilisee.values())
    m.minimize(POIDS_CP["presence"] * presence + POIDS_CP["attente"] * attente
               + POIDS_CP["ecart"] * (cmax - cmin) + POIDS_CP["paires"] * paires)

    variables = {"y": y, "a": a, "b": b, "w": w, "wf": wf, "v": paire_utilisee,
                 "o": present, "u": u, "bornes": bornes, "cmax": cmax, "cmin": cmin}
    return m, variables


def donner_indice(modele, variables, inst, etat):
    """Indique au solveur le planning du glouton comme point de départ.
    On donne la valeur de TOUTES les variables, auxiliaires comprises : sinon le solveur
    part d'une version « gonflée » du planning (jours, couples, attentes surestimés)."""
    seances = etat.seances

    # Qui est présent, à quel moment, et charges
    presents = {}                                     # (t, moment) -> 1
    jours = defaultdict(list)                         # (t, jour) -> créneaux
    charges = {t: 0 for t in inst.enseignants}
    for (e, ph), (p, x, mo, _) in seances.items():
        ts = {p, x} | ({inst.encadrant[e]} if ph == "final" else set())
        for t in ts:
            presents[t, mo] = 1
            jours[t, mo[0]].append(mo[1])
            charges[t] += 1
    couples = {(p, x) for (_, ph), (p, x, _, _) in seances.items() if ph == "predefence"}

    def jury(e):
        p, x, _, _ = seances[(e, "predefence")]
        return p, x

    for (e, k), var in variables["y"].items():
        modele.add_hint(var, inst.jurys[e][k] == jury(e))
    for (e, mo), var in variables["a"].items():
        modele.add_hint(var, seances[(e, "predefence")][2] == mo)
    for (e, mo, r), var in variables["b"].items():
        _, _, mo_f, salle = seances[(e, "final")]
        modele.add_hint(var, (mo_f, salle) == (mo, r))
    for (e, t, mo), var in variables["w"].items():
        modele.add_hint(var, t in jury(e) and seances[(e, "predefence")][2] == mo)
    for (e, t, mo), var in variables["wf"].items():
        modele.add_hint(var, t in jury(e) and seances[(e, "final")][2] == mo)
    for pxy, var in variables["v"].items():
        modele.add_hint(var, pxy in couples)
    for (t, mo), var in variables["o"].items():
        modele.add_hint(var, (t, mo) in presents)
    for (t, j), var in variables["u"].items():
        modele.add_hint(var, (t, j) in jours)
    for (t, j), (premier, dernier, att) in variables["bornes"].items():
        c = jours.get((t, j))
        modele.add_hint(premier, min(c) if c else 0)
        modele.add_hint(dernier, max(c) if c else 0)
        modele.add_hint(att, max(c) - min(c) + 1 - len(c) if c else 0)
    modele.add_hint(variables["cmax"], max(charges.values()))
    modele.add_hint(variables["cmin"], min(charges.values()))


def lire_solution(solveur, variables, inst):
    """Reconstruit un état à partir des valeurs trouvées par le solveur."""
    y, a, b = variables["y"], variables["a"], variables["b"]
    etat = Etat(inst)
    for e in inst.etudiants:
        k = next(k for k in range(len(inst.jurys[e])) if solveur.boolean_value(y[e, k]))
        p, x = inst.jurys[e][k]
        mo = next(m2 for m2 in inst.moments_pre[e] if solveur.boolean_value(a[e, m2]))
        placer(etat, e, "predefence", p, x, mo)
    for (e, m2, r), var in b.items():
        if solveur.boolean_value(var):
            p, x, _, _ = etat.seances[(e, "predefence")]
            placer(etat, e, "final", p, x, m2, r)
    return etat


def resoudre_cpsat(inst, etat_glouton, limite_s, graine=0):
    """Résout avec CP-SAT pendant au plus limite_s secondes (1 thread).
    Renvoie (etat, statut). Si le solveur ne trouve rien, renvoie le planning du glouton."""
    from ortools.sat.python import cp_model           # importé ici : les autres méthodes n'en dépendent pas
    import time

    debut = time.perf_counter()
    modele, variables = construire_modele(inst, cp_model)
    donner_indice(modele, variables, inst, etat_glouton)

    # Le solveur dépasse un peu sa limite en s'arrêtant (environ 0,5 s mesuré) :
    # on lui retire une seconde pour que l'exécution reste dans le budget.
    reste = limite_s - (time.perf_counter() - debut) - 1.0
    if reste <= 1:
        return etat_glouton, "build_timeout"

    solveur = cp_model.CpSolver()
    solveur.parameters.max_time_in_seconds = reste
    solveur.parameters.num_workers = 1
    solveur.parameters.random_seed = graine
    statut = solveur.solve(modele)

    if statut == cp_model.OPTIMAL:
        return lire_solution(solveur, variables, inst), "optimal"
    if statut == cp_model.FEASIBLE:
        return lire_solution(solveur, variables, inst), "time_limit"
    if statut == cp_model.INFEASIBLE:
        return etat_glouton, "infeasible"
    return etat_glouton, "no_solution_kept_initial"
