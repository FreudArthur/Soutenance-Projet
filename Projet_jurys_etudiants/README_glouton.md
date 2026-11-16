# Glouton A/R1 — méthode de référence

Ce dossier contient le modèle et le **Glouton A/R1**, méthode de référence du projet. Le solveur prend directement les instances JSON V4.0 du dossier `data/` et produit le format de solution attendu. Il utilise Python 3.10 ou plus récent, sans paquet supplémentaire.

## Modèle

Le solveur suit la modélisation du groupe. Les données sont les ensembles d’étudiants `E`, d’enseignants `T` et de salles `R`, les étudiants admissibles `E_F`, les encadrants `sup(e)`, les domaines, habilitations, disponibilités, périodes et plafonds journaliers.

Pour chaque étudiant `e`, les décisions sont :

- `p_e` : président ;
- `x_e` : examinateur ;
- `pre_e` : moment de pré-soutenance ;
- pour `e` admissible uniquement, `fin_e` : moment de finale et `s_e` : salle.

Un moment est le couple `(jour, créneau)`. Ainsi, le même couple `(p_e, x_e)` sert aux deux phases. Les domaines des variables sont :

- `p_e` : enseignants habilités comme président ; l’encadrant en est exclu si l’étudiant est admissible ;
- `x_e` : enseignants habilités comme examinateur et couvrant le domaine de l’étudiant ; l’encadrant en est exclu si l’étudiant est admissible ;
- `pre_e` : moments de `predefence_days` où l’étudiant est disponible ;
- `fin_e` : moments de `final_defence_days` où l’étudiant et son encadrant sont disponibles ;
- `s_e` : salles de l’instance.

Les autres disponibilités du jury et de la salle sont contrôlées quand les placements sont générés. Cette séparation correspond au modèle : domaines des variables pour les restrictions propres à une décision, puis contraintes entre décisions et ressources.

Les contraintes de faisabilité implémentées correspondent aux C1–C7 de la modélisation :

| Contrainte | Application dans le solveur |
|---|---|
| C1 — président différent de l’examinateur | Le couple ordonné est rejeté si les deux enseignants sont identiques. |
| C2 — jury disponible | Les deux membres doivent être disponibles à la pré-soutenance et à la finale. |
| C3 — pas de chevauchement enseignant | Aucune personne présente ne peut avoir deux séances au même moment. L’encadrant est compté comme présent à la finale, pas séparément à la pré-soutenance. |
| C4 — salle disponible | La salle choisie doit être disponible au moment de la finale. |
| C5 — pas de chevauchement de salle | Une salle ne peut accueillir deux finales au même moment. |
| C6 — plafond journalier enseignant | Les séances de pré-soutenance et de finale sont comptées pour chaque enseignant présent, rapporteur inclus en finale. |
| C7 — plafond journalier salle | Le nombre de finales affectées à une salle ne dépasse pas son plafond. |

Les domaines imposent aussi la couverture des phases, les habilitations, le domaine de l’examinateur, la disponibilité de l’étudiant, les périodes autorisées, l’absence de salle en ligne, la continuité du jury et la distinction de l’encadrant lors d’une finale.

### Construction gloutonne et retour arrière

Le solveur compte les placements compatibles avec les domaines de chaque étudiant et traite en premier celui qui en a le moins. Ce décompte prend en compte les habilitations, les disponibilités de l’étudiant et du jury, les disponibilités de l’encadrant en finale et les salles accessibles. En cas d’égalité, l’ordre du fichier est conservé.

Pour l’étudiant courant, les couples de jury sont ordonnés afin d’équilibrer les charges déjà affectées ; à score égal, un couple déjà utilisé est préféré. Le solveur parcourt ensuite les moments et salles dans l’ordre des données et de l’horizon, en retenant le premier placement compatible avec les séances déjà planifiées. En cas de blocage, il peut annuler une décision précédente et essayer son placement suivant. Par défaut, le retour arrière remonte d’un étudiant (`--backtrack-depth 1`) et le budget de calcul est de 60 secondes.

Cette méthode déterministe cherche une solution faisable ; elle ne garantit pas l’optimisation des cinq critères de qualité. Un échec dans le budget ne prouve pas l’irréalisabilité.

## Données et validation

L’entrée suit le schéma officiel V4.0 : dimensions `days` et `slots_per_day`, habilitations dans `eligible_roles`, et disponibilités regroupées par jour sous la forme `{ "day": 0, "slots": [0, 1] }`. Les identifiants sont conservés sans les utiliser pour trier les choix.

La sortie contient uniquement `schema_version`, `instance_id` et `sessions`, avec les champs de séance prescrits. Le programme relit le JSON exporté et contrôle les contraintes implémentées. S’il trouve le `validator.py` officiel dans le même dossier, il le lance automatiquement après l’export et affiche ses métriques. Sinon, lance le validateur officiel séparément : il fait foi et calcule les cinq métriques.

## Lancer

Depuis la racine du dépôt :

```powershell
python Projet_jurys_etudiants\solve.py Projet_jurys_etudiants\examples\small.json Projet_jurys_etudiants\examples\solution.json
python -m unittest discover -s Projet_jurys_etudiants\tests -t . -v
```

Avec une instance du jeu de données :

```powershell
python Projet_jurys_etudiants\solve.py Projet_jurys_etudiants\data\small_01.json Projet_jurys_etudiants\submission.json --time-limit 60 --backtrack-depth 1
python Projet_jurys_etudiants\validator.py Projet_jurys_etudiants\data\small_01.json Projet_jurys_etudiants\submission.json
```

`examples/small.json` est une petite instance de démonstration au format officiel. Le validateur officiel, les données et le visualiseur restent ceux du dossier de projet fourni sur la branche `Loan`.
