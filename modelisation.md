# Modélisation : planification des soutenances

Ce document décrit le modèle sur papier : les données, les variables de décision, leurs domaines et les contraintes. Il ne dépend d'aucune méthode de résolution. Le glouton, le recuit simulé et CP-SAT s'appuient tous sur ce même modèle.

## 0. Le problème en trois phrases

Pour chaque étudiant, on choisit un président, un examinateur, et un moment pour sa pré-soutenance (en ligne, sans salle). S'il est admissible en finale, on choisit aussi un moment et une salle pour sa finale, avec le même président et le même examinateur. L'encadrant est déjà connu : il n'assiste qu'à la finale, comme rapporteur.

## 1. Les données

Ce sont les informations lues dans le fichier d'instance. On ne les décide pas.

| Notation | Sens |
|---|---|
| E | ensemble des étudiants |
| E_F ⊆ E | étudiants admissibles en finale (`eligible_final = true`) |
| T | ensemble des enseignants |
| R | ensemble des salles |
| P ⊆ T | enseignants habilités à être président |
| X(e) ⊆ T | enseignants habilités à être examinateur **et** qui couvrent le domaine de l'étudiant e |
| sup(e) ∈ T | encadrant de l'étudiant e (fixé) |
| J_pre | jours autorisés pour les pré-soutenances |
| J_fin | jours autorisés pour les finales |
| C | créneaux d'une journée, numérotés de 0 à S−1 |
| D_e, D_t, D_r | disponibilités de l'étudiant e, de l'enseignant t, de la salle r |
| M_t, M_r | plafond de séances par jour pour l'enseignant t, pour la salle r |

**Un « moment »** est un couple (jour, créneau). Par exemple (0, 2) désigne le jour 0, créneau 2.

**Une disponibilité** est un ensemble de moments. Écrire (0, 2) ∈ D_t veut dire « l'enseignant t est libre le jour 0 au créneau 2 ». Un moment absent de l'ensemble signifie que la personne ou la salle n'est pas disponible.

Rappel : J_pre et J_fin n'ont aucun jour en commun, et tous les jours de pré-soutenance sont avant tous les jours de finale. Les jours ne sont pas forcément consécutifs (exemple : 0, 2, 4, 6).

## 2. Les variables de décision

Ce sont les choix que fait le programme. Pour chaque étudiant e :

| Variable | Sens | Existe pour |
|---|---|---|
| p_e | son président | tous les étudiants |
| x_e | son examinateur | tous les étudiants |
| pre_e | le moment de sa pré-soutenance | tous les étudiants |
| fin_e | le moment de sa finale | les admissibles seulement |
| s_e | la salle de sa finale | les admissibles seulement |

Un étudiant admissible a donc 5 variables, un non admissible en a 3.

Deux choix importants :

- **Un seul président et un seul examinateur par étudiant**, utilisés pour les deux phases. On ne crée pas un « président de finale » à part.
- **Le jour et le créneau sont regroupés dans une seule variable** (pre_e ou fin_e). On aurait pu écrire deux variables séparées (jour et créneau), ce qui donnerait 7 variables au lieu de 5. Les deux versions décrivent le même planning. On préfère le regroupement parce qu'une disponibilité porte sur le couple (jour, créneau), pas sur le jour seul ni sur le créneau seul.

## 3. Les domaines

Le domaine d'une variable est l'ensemble des valeurs qu'elle a le droit de prendre.

| Variable | Domaine | En français |
|---|---|---|
| p_e | P, privé de sup(e) si e ∈ E_F | un enseignant habilité président. Si l'étudiant va en finale, ce n'est pas son encadrant |
| x_e | X(e), privé de sup(e) si e ∈ E_F | un enseignant habilité examinateur qui couvre le domaine de l'étudiant. Même remarque pour l'encadrant |
| pre_e | les (j, c) tels que j ∈ J_pre et (j, c) ∈ D_e | un moment situé dans la période des pré-soutenances, où l'étudiant est libre |
| fin_e | les (j, c) tels que j ∈ J_fin, (j, c) ∈ D_e et (j, c) ∈ D_sup(e) | un moment situé dans la période des finales, où l'étudiant **et** son encadrant sont libres |
| s_e | R | n'importe quelle salle |

**Pourquoi l'encadrant est retiré seulement pour les admissibles.** En finale, le président, l'examinateur et l'encadrant doivent être trois personnes différentes. Comme le jury est le même dans les deux phases, l'encadrant d'un admissible ne peut être ni son président ni son examinateur. Un étudiant non admissible n'a pas de finale, donc son encadrant peut très bien siéger dans son jury de pré-soutenance.

**Pourquoi l'encadrant apparaît dans le domaine de fin_e.** Il est connu d'avance et il est présent à la finale. On peut donc écarter dès le départ les moments où il n'est pas libre.

**Exemple.** Un étudiant disponible ainsi pendant les jours de pré-soutenance :

| | créneau 0 | créneau 1 | créneau 2 |
|---|---|---|---|
| jour 0 | oui | non | oui |
| jour 1 | non | oui | oui |

a pour domaine pre_e ∈ { (0,0), (0,2), (1,1), (1,2) }.

### Ce que les domaines règlent déjà

En choisissant bien les variables et leurs domaines, plusieurs règles du sujet sont respectées automatiquement. Il n'y a pas de contrainte à écrire pour elles.

| Règle du sujet | Pourquoi elle est toujours vraie |
|---|---|
| Une pré-soutenance par étudiant, sans doublon | il existe une seule variable pre_e par étudiant |
| Une finale pour chaque admissible, aucune pour les autres | fin_e et s_e n'existent que pour E_F |
| Pas de salle en pré-soutenance | aucune variable de salle pour cette phase |
| Même président et même examinateur dans les deux phases | p_e et x_e sont partagés |
| Président habilité | domaine de p_e |
| Examinateur habilité et du bon domaine | domaine de x_e |
| Encadrant différent du président et de l'examinateur en finale | sup(e) retiré des domaines |
| Pré-soutenance et finale dans leur période | domaines de pre_e et fin_e |
| Étudiant disponible | domaines de pre_e et fin_e |
| Encadrant disponible à la finale | domaine de fin_e |
| Un étudiant ne se chevauche pas avec lui-même | ses deux séances ne sont jamais le même jour |

## 4. Qui est présent à une séance

Cette notion sert dans plusieurs contraintes.

> Pres_pre(e) = { p_e , x_e }
>
> Pres_fin(e) = { p_e , x_e , sup(e) }

Ce sont les enseignants présents à la pré-soutenance et à la finale de l'étudiant e.

L'encadrant n'est pas dans Pres_pre(e). S'il siège quand même à la pré-soutenance (possible seulement pour un non admissible), c'est qu'il est président ou examinateur, donc il est déjà dans l'ensemble.

**Exemple.** Si p_A = T01, x_A = T07 et sup(A) = T05, alors Pres_pre(A) = {T01, T07} et Pres_fin(A) = {T01, T07, T05}.

## 5. Les contraintes

Il reste sept contraintes à écrire. Ce sont celles qui relient plusieurs variables entre elles.

Lecture des symboles : ∀ veut dire « pour tout », ∈ « appartient à », ⟹ « implique » (si... alors), ∩ « intersection », ∅ « ensemble vide », # « nombre d'éléments de ».

Exemple utilisé partout :

| Étudiant | p_e | x_e | sup(e) | pre_e | fin_e | s_e |
|---|---|---|---|---|---|---|
| A | T01 | T07 | T05 | (0, 2) | (5, 1) | R1 |
| B | T02 | T07 | T05 | à choisir | à choisir | à choisir |

### C1. Président et examinateur différents

> ∀ e ∈ E : p_e ≠ x_e

Pour tout étudiant, le président et l'examinateur sont deux personnes différentes.

Cette contrainte est utile parce que certains enseignants ont les deux habilitations.

### C2. Le jury est disponible

> ∀ e ∈ E, ∀ t ∈ {p_e, x_e} : pre_e ∈ D_t
>
> ∀ e ∈ E_F, ∀ t ∈ {p_e, x_e} : fin_e ∈ D_t

Le moment choisi pour une séance doit être dans les disponibilités du président et dans celles de l'examinateur.

Exemple : pour A, il faut (0, 2) ∈ D_T01 et (0, 2) ∈ D_T07, puis (5, 1) ∈ D_T01 et (5, 1) ∈ D_T07.

L'étudiant et l'encadrant n'apparaissent pas ici, ils sont déjà traités par les domaines.

### C3. Un enseignant n'est pas à deux séances en même temps

> ∀ e ≠ e' ∈ E : pre_e = pre_e' ⟹ Pres_pre(e) ∩ Pres_pre(e') = ∅
>
> ∀ e ≠ e' ∈ E_F : fin_e = fin_e' ⟹ Pres_fin(e) ∩ Pres_fin(e') = ∅

Si deux étudiants passent au même moment, leurs deux séances n'ont aucun enseignant en commun.

Exemple en pré-soutenance : si B passait aussi à (0, 2), on comparerait {T01, T07} et {T02, T07}. T07 est dans les deux, donc c'est interdit.

Exemple en finale : si B passait à (5, 1) comme A, on comparerait {T01, T07, T05} et {T02, T07, T05}. T05 est dans les deux. Conséquence : **deux étudiants du même encadrant n'ont jamais leur finale au même moment**. En pré-soutenance, c'est permis, à condition que leurs jurys n'aient personne en commun.

Deux séances à des créneaux qui se suivent (2 puis 3) ne se chevauchent pas. Et on ne compare jamais une pré-soutenance avec une finale, puisqu'elles n'ont jamais lieu le même jour.

### C4. La salle est disponible

> ∀ e ∈ E_F : fin_e ∈ D_(s_e)

Le moment de la finale doit être dans les disponibilités de la salle choisie.

Exemple : pour A, il faut (5, 1) ∈ D_R1.

### C5. Une salle n'accueille qu'une finale à la fois

> ∀ e ≠ e' ∈ E_F : fin_e = fin_e' ⟹ s_e ≠ s_e'

Deux finales au même moment sont dans deux salles différentes.

### C6. Plafond journalier des enseignants

> ∀ t ∈ T, ∀ j ∈ J_pre : #{ e ∈ E : jour(pre_e) = j et t ∈ Pres_pre(e) } ≤ M_t
>
> ∀ t ∈ T, ∀ j ∈ J_fin : #{ e ∈ E_F : jour(fin_e) = j et t ∈ Pres_fin(e) } ≤ M_t

Pour chaque enseignant et chaque jour, on compte les séances de ce jour où il est présent. Ce nombre ne dépasse pas son plafond. jour(pre_e) désigne le jour du moment pre_e.

Tous les rôles comptent : président, examinateur, et rapporteur en finale.

Exemple : si M_T05 = 4 et que T05 encadre 6 admissibles, leurs finales ne peuvent pas toutes avoir lieu le même jour.

### C7. Plafond journalier des salles

> ∀ r ∈ R, ∀ j ∈ J_fin : #{ e ∈ E_F : jour(fin_e) = j et s_e = r } ≤ M_r

Chaque salle accueille au plus M_r finales par jour.

Une salle peut donc être libre à un créneau et refuser quand même une finale, parce qu'elle a atteint son quota du jour.

## 6. Récapitulatif

| Contrainte | Elle porte sur | Variables reliées |
|---|---|---|
| C1 | un étudiant | président et examinateur |
| C2 | un étudiant | jury et moment |
| C4 | un étudiant | moment et salle |
| C3 | deux étudiants | jurys et moments |
| C5 | deux étudiants | moments et salles |
| C6 | tous les étudiants d'un même jour | jurys et moments |
| C7 | tous les étudiants d'un même jour | moments et salles |

Un planning est valide quand chaque variable prend une valeur de son domaine et que C1 à C7 sont toutes vraies.

Reste à écrire : la formalisation des cinq critères de qualité et la stratégie pour les arbitrer.
