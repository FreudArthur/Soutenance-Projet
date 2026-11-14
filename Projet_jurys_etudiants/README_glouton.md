# Glouton A/R1 — méthode de référence

Ce dossier contient le modèle et le **Glouton A/R1**, méthode de référence du projet. Le solveur prend directement les instances JSON V4.0 du dossier `data/` et produit le format de solution attendu. Il utilise Python 3.10 ou plus récent, sans paquet supplémentaire.

## Modèle

Pour chaque étudiant, le solveur choisit un couple ordonné président/examinateur, puis un jour et un créneau pour chaque phase requise. Une salle est choisie uniquement pour la finale. Le couple de jury reste identique entre pré-soutenance et finale.

Le solveur respecte les contraintes impératives du sujet : couverture des étudiants admissibles, habilitations et domaine de l’examinateur, distinction des membres du jury, disponibilité des participants et des salles, périodes communes, absence de chevauchement, plafonds journaliers et continuité du jury.

Il parcourt d’abord les étudiants estimés les plus contraints. Pour chaque étudiant, il essaie les jurys qui équilibrent le mieux les charges déjà attribuées, réutilise un couple existant en cas d’égalité, puis prend le premier créneau compatible. L’ordre du fichier départage les égalités ; les identifiants ne servent pas à trier. En cas de blocage, il peut annuler une décision précédente et essayer le placement suivant. Par défaut, le retour arrière remonte d’un étudiant (`--backtrack-depth 1`) et le budget de calcul est de 60 secondes. La méthode est déterministe ; elle cherche une solution faisable, sans garantir l’optimisation des cinq critères de qualité. Un échec dans le budget ne prouve pas l’irréalisabilité.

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
