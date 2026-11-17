# Vérification des contraintes C2 à C7 et mise à jour de l'état du planning.

from collections import Counter


# État du planning en construction
class Etat:
    def __init__(self, inst):
        self.inst = inst
        self.seances = {}             # (e, phase) -> (p, x, moment, salle)
        self.occupe_ens = set()       # (t, jour, creneau)
        self.nb_ens = Counter()       # (t, jour) -> nb de séances
        self.occupe_salle = set()     # (r, jour, creneau)
        self.nb_salle = Counter()     # (r, jour) -> nb de finales
        
        
# Qui est dans la piece

def presents(inst, e, phase, p, x):
    if phase == "final":
        return {p, x, inst.encadrant[e]}
    return {p, x}


# Les enseignants libres a ce moment  

def enseignants_libres(etat:Etat , profs, moment):
    jour, creneau = moment
    return all((t, jour, creneau) not in etat.occupe_ens for t in profs)

# Le président et l’examinateur sont-ils libres à ce moment ?
def jury_disponible(inst, p, x, moment):                     
    return moment in inst.dispo_ens[p] and moment in inst.dispo_ens[x]


# La salle est-elle ouverte à ce moment ?
def salle_disponible(inst, r, moment):                       
    return moment in inst.dispo_salle[r]


# La salle est-elle déjà occupée à ce moment ?

def salle_libre(etat, r, moment):                           
    jour, creneau = moment
    return (r, jour, creneau) not in etat.occupe_salle


# Chaque présent peut-il encore prendre une séance ce jour ?
def sous_plafond_ens(etat, profs, jour):                      
    plafond = etat.inst.plafond_ens
    return all(etat.nb_ens[(t, jour)] < plafond[t] for t in profs)


# La salle peut-elle encore accueillir une finale ce jour ?
def sous_plafond_salle(etat, r, jour):                 
    return etat.nb_salle[(r, jour)] < etat.inst.plafond_salle[r]


# Test complet d'un placement : oui ou non, sans rien modifier
def peut_placer(etat, e, phase, p, x, moment, salle=None):
    inst = etat.inst
    jour = moment[0]
    profs = presents(inst, e, phase, p, x)

    if not jury_disponible(inst, p, x, moment):
        return False
    if phase == "final":
        if salle is None or not salle_disponible(inst, salle, moment):
            return False
        if not salle_libre(etat, salle, moment):
            return False
    if not enseignants_libres(etat, profs, moment):
        return False
    if not sous_plafond_ens(etat, profs, jour):
        return False
    if phase == "final" and not sous_plafond_salle(etat, salle, jour):
        return False
    return True


# Les fonctions de modifications

# On inscrit la séance dans le planning
def placer(etat, e, phase, p, x, moment, salle=None):
    
    # Garde-fous : ces cas ne peuvent arriver que si le code appelant est buggé
    if (e, phase) in etat.seances:
        raise ValueError(f"{e} a déjà une séance {phase}")
    if phase == "final" and salle is None:
        raise ValueError(f"finale de {e} sans salle")
    if phase == "final" and not etat.inst.admissible[e]:
        raise ValueError(f"{e} n'est pas admissible en finale")
    jour, creneau = moment
    etat.seances[(e, phase)] = (p, x, moment, salle)
    for t in presents(etat.inst, e, phase, p, x):
        etat.occupe_ens.add((t, jour, creneau))
        etat.nb_ens[(t, jour)] += 1
    if phase == "final":
        etat.occupe_salle.add((salle, jour, creneau))
        etat.nb_salle[(salle, jour)] += 1


# On retire la séance du planning (inverse exact de placer)
def retirer(etat, e, phase):
    if (e, phase) not in etat.seances:
        raise ValueError(f"aucune séance {phase} pour {e}")
    p, x, moment, salle = etat.seances.pop((e, phase))
    jour, creneau = moment
    for t in presents(etat.inst, e, phase, p, x):
        etat.occupe_ens.discard((t, jour, creneau))
        etat.nb_ens[(t, jour)] -= 1
    if phase == "final":
        etat.occupe_salle.discard((salle, jour, creneau))
        etat.nb_salle[(salle, jour)] -= 1