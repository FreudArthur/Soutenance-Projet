# Lire un fichier d'instance et préparer tout ce qui ne changera plus pendant la résolution.

import json


def _dispo(objet):
    """Convertit la liste "availability" du JSON en ensemble de moments (jour, créneau).
    Ex. [{"day": 0, "slots": [1, 2]}] -> {(0, 1), (0, 2)}"""
    return {(a["day"], c) for a in objet["availability"] for c in a["slots"]}


class Instance:
    def __init__(self, chemin):
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)

        # etage 1 : listes de base 
        self.id = d["instance_id"]
        self.etudiants = [s["id"] for s in d["students"]]
        self.enseignants = [t["id"] for t in d["teachers"]]
        self.salles = [r["id"] for r in d["rooms"]]
        self.jours_pre = sorted(d["predefence_days"])
        self.jours_fin = sorted(d["final_defence_days"])

        # etage 2 : informations rangées par identifiant 
        etu = d["students"]
        ens = d["teachers"]
        sal = d["rooms"]

        self.encadrant = {s["id"]: s["supervisor_id"] for s in etu}
        self.domaine = {s["id"]: s["domain"] for s in etu}
        self.admissible = {s["id"]: s["eligible_final"] for s in etu}

        self.dispo_etu = {s["id"]: _dispo(s) for s in etu}
        self.dispo_ens = {t["id"]: _dispo(t) for t in ens}
        self.dispo_salle = {r["id"]: _dispo(r) for r in sal}

        self.plafond_ens = {t["id"]: t["max_sessions_per_day"] for t in ens}
        self.plafond_salle = {r["id"]: r["max_sessions_per_day"] for r in sal}

        # Ensemble des enseignants habilités président
        self.peut_presider = {t["id"] for t in ens if "president" in t["eligible_roles"]}
        # Domaines que chaque enseignant peut examiner (vide s'il n'est pas examinateur)
        self.peut_examiner = {
            t["id"]: set(t["domains"]) if "examiner" in t["eligible_roles"] else set()
            for t in ens
        }

        # etage 3 : domaines des variables (listes triées)
        # Les tris rendent le glouton déterministe : même entrée, même résultat.
        jours_pre = set(self.jours_pre)
        jours_fin = set(self.jours_fin)

        self.jurys = {}         # e -> [(president, examinateur), ...]
        self.moments_pre = {}   # e -> [(jour, creneau), ...]
        self.moments_fin = {}   # e -> [(jour, creneau), ...]  (admissibles seulement)

        presidents = sorted(self.peut_presider)
        for e in self.etudiants:
            sup = self.encadrant[e]
            adm = self.admissible[e]

            # Examinateurs : rôle examinateur ET domaine de l'étudiant
            examinateurs = sorted(t for t in self.enseignants
                                  if self.domaine[e] in self.peut_examiner[t])

            # Jurys : p != x (C1) et, si admissible, encadrant exclu des deux rôles
            self.jurys[e] = [
                (p, x) for p in presidents for x in examinateurs
                if p != x and not (adm and sup in (p, x))
            ]

            # Pré : étudiant disponible, jour dans la période des pré-soutenances
            self.moments_pre[e] = sorted(m for m in self.dispo_etu[e] if m[0] in jours_pre)

            # Finale : étudiant ET encadrant disponibles, jour dans la période des finales
            if adm:
                communs = self.dispo_etu[e] & self.dispo_ens[sup]
                self.moments_fin[e] = sorted(m for m in communs if m[0] in jours_fin)

        #Contrôles : un domaine vide rend l'instance irréalisable
        for e in self.etudiants:
            if not self.jurys[e]:
                raise ValueError(f"{e} n'a aucun jury possible")
            if not self.moments_pre[e]:
                raise ValueError(f"{e} n'a aucun moment de pré-soutenance possible")
            if self.admissible[e] and not self.moments_fin[e]:
                raise ValueError(f"{e} n'a aucun moment de finale possible")


if __name__ == "__main__":
    import sys
    chemin = sys.argv[1] if len(sys.argv) > 1 else "data/small_01.json"
    inst = Instance(chemin)
    print(f"{inst.id} : {len(inst.etudiants)} étudiants, "
          f"{len(inst.enseignants)} enseignants, {len(inst.salles)} salles")
    print(f"{'étudiant':<10}{'jurys':>7}{'pré':>6}{'finale':>8}")
    for e in inst.etudiants:
        print(f"{e:<10}{len(inst.jurys[e]):>7}{len(inst.moments_pre[e]):>6}"
              f"{len(inst.moments_fin.get(e, [])):>8}")
