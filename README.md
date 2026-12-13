# Outils de résolution de problèmes d’optimisation

Année académique 2026 - 2027  
Université : Université d’Abomey-Calavi  
Établissement : Institut de Formation et de Recherche en Informatique (IFRI)  
Grade : Licence 3 en Intelligence Artificielle  
Chargé du cours : Dr Ing. (MC) Houndji Vinasetan Ratheil, https://ratheil.info

## Projet 2026-2027 / Planification automatique de soutenances

Version 4.0

## Notre travail

Trois méthodes pour planifier les pré-soutenances et les soutenances finales des 30 instances :

- **glouton** (méthode de référence) : `resolve/greedy.py`
- **recuit simulé**, qui part du planning du glouton : `resolve/recuit.py`
- **CP-SAT** (Google OR-Tools), avec le glouton comme point de départ : `resolve/cpsat.py`

Le rapport (`Rapport_planification_des_soutenances.docx`) explique le modèle, les méthodes, le protocole et les résultats. La présentation est dans `Presentation_planification_soutenances.pptx`.

Dépôt : https://github.com/FreudArthur/Soutenance-Projet

### Installation

Testé avec Python 3.12.10 sous Windows 11.

```
pip install "ortools>=9.15,<9.16" matplotlib
```

OR-Tools ne sert qu'à CP-SAT, et matplotlib qu'aux figures. Le glouton et le recuit n'utilisent que la bibliothèque standard.

### Reproduire un cas

Toutes les commandes se lancent depuis la racine du projet.

```
python resolve/run.py --instances small_01 --methodes glouton recuit --graines 0 --limite 60 --sortie essai
python validator.py data/small_01.json essai/recuit/small_01_s0.json
```

La première commande écrit `essai/resultats.csv` (une ligne par exécution), les plannings JSON et le rapport du validateur de chacun (`.validation.json`). La seconde relance le validateur à la main sur un planning.

### Reproduire la campagne complète

```
python resolve/run.py                       # glouton + recuit, 30 instances, graines 0 à 4 (180 exécutions)
python resolve/run.py --methodes cpsat      # CP-SAT, 30 instances (30 exécutions)
python resolve/analyse.py                   # tableaux et figures dans resultats/analyse/
```

Réglages de la campagne : 60 s par exécution (lecture de l'instance et glouton compris), 1 thread, graines 0 à 4 pour le recuit, poids (5, 3, 2, 1, 1) pour présence, attente, écart, ruptures et couples. Compter environ 3 h 30 sur un seul cœur. Une exécution déjà présente dans le CSV est sautée, donc on peut relancer après une interruption. Lancer la campagne sur secteur et sans mise en veille : sur batterie, les temps ne sont plus comparables.

### Partie libre

Trois expériences sur small_01, medium_03 et large_01. Elles utilisent chacune un thread et peuvent tourner en parallèle, dans trois terminaux.

```
python -u resolve/experiences.py cpsat  --duree 1200     # CP-SAT pendant 20 min
python -u resolve/experiences.py recuit --duree 1200     # recuit pendant 20 min, graine 0
python -u resolve/experiences.py poids  --graines 0 1 2  # recuit de 60 s avec 4 jeux de poids
python resolve/experiences_analyse.py                    # figures et resume.md
```

Les résultats vont dans `resultats/experiences/`.

### Organisation

| Chemin | Contenu |
|---|---|
| `resolve/instance.py` | lecture d'une instance |
| `resolve/checker.py` | état d'un planning, contraintes C1 à C7, placer et retirer une séance |
| `resolve/metrics.py` | les cinq critères et le coût pondéré |
| `resolve/greedy.py`, `recuit.py`, `cpsat.py` | les trois méthodes |
| `resolve/solution.py` | export JSON et appel au validateur |
| `resolve/run.py` | campagne officielle |
| `resolve/analyse.py` | tableaux et figures de la campagne |
| `resolve/experiences.py`, `experiences_analyse.py` | partie libre |
| `resolve/diag_cpsat.py` | diagnostic de CP-SAT sur une instance (`python resolve/diag_cpsat.py small_01 10 1`) |
| `resultats/resultats.csv` | une ligne par exécution de la campagne (210 lignes) |
| `resultats/configuration*.json` | machine, versions et réglages de chaque lancement |
| `resultats/glouton/`, `recuit/`, `cpsat/` | plannings JSON de la campagne |
| `resultats/analyse/` | tableaux et figures du rapport |
| `resultats/experiences/` | CSV, plannings et figures de la partie libre |
| `modelisation.md`, `journal.md`, `questions_ouvertes.md` | notes de travail |

## Ressources fournies par l'enseignant

### Commencer
1. Lire Sujet_etudiant_jurys_et_soutenances.pdf (le Word contient le même sujet).
2. Lire data/README.md : sens des champs et conventions.
3. Examiner examples/demo_instance.json et examples/demo_solution.json, petit exemple indépendant des 30 instances.
4. Exécuter : python validator.py examples/demo_instance.json examples/demo_solution.json
5. Ouvrir visualiseur.html dans un navigateur récent, puis cliquer « Mini-démo » ou importer une instance et une solution.

Python 3.10 ou ultérieur suffit pour le validateur. Aucune bibliothèque supplémentaire n’est nécessaire. Le visualiseur ne nécessite ni serveur, ni connexion Internet, ni installation. Les fichiers sont lus localement, sans envoi de données.

### Contenu
- Sujet étudiant : objectifs, contraintes, critères, expérimentation, livrables, barème.
- data/ : 30 instances JSON, manifeste JSON/CSV et dictionnaire français.
- instance.schema.json et solution.schema.json : formats machine ; validator.py complète les règles structurelles avec les contraintes métier.
- schema_contract.md : contrat technique détaillé en anglais, équivalent des règles françaises.
- examples/ : petite démonstration et gabarit de solution vide à compléter.
- templates/resultats.csv : en-tête pour consigner chaque exécution.
- tests/ : tests du validateur ; lancer python -m unittest discover -s tests -v.
- visualiseur.html : vues par salle, enseignant ou étudiant, filtres, frise, tableau, diagnostics et cinq indicateurs.

### Produire et vérifier une solution
Depuis le dossier extrait :
python validator.py data/small_01.json mon_planning.json

Le fichier mon_planning.json doit suivre solution.schema.json. Il porte l’identifiant exact de l’instance. Aucun champ de commentaire ou de résultat expérimental ne doit être ajouté à ce JSON ; conserver ces informations dans le CSV de résultats.
Le gabarit vide n’est pas une solution valide. Un planning invalide n’a pas de métriques comparables.

Les jours et créneaux sont des indices entiers à partir de zéro, sans correspondance imposée avec une date réelle ou une heure. Chaque séance dure exactement un créneau, pour les deux phases. Les jours communs de pré-soutenance sont donnés par predefence_days ; ceux des soutenances finales par final_defence_days. Ces deux périodes sont non vides, disjointes et ordonnées : tous les jours de pré-soutenance précèdent les jours de soutenance finale. Il n’y a ni durée à renseigner ni délai individuel à choisir. L’admissibilité finale est une donnée fournie ; elle n’est pas une décision de l’algorithme.

Les 30 données sont synthétiques et réalisables. Aucune solution de ces 30 cas ni aucun solveur n’est fourni. La mini-démo de trois étudiants sert uniquement à comprendre les formats et l’outil.

### Utiliser le visualiseur
Après extraction du ZIP, ouvrir visualiseur.html dans un navigateur sur ordinateur. Charger d’abord une instance JSON, puis le planning JSON correspondant. Changer les filtres et vues pour examiner les affectations et cliquer sur une séance pour ses détails. Le bouton d’effacement retire les fichiers de la session. Les indicateurs portent sur le planning complet, même lorsqu’une vue est filtrée.
Les diagnostics JavaScript facilitent l’exploration ; le validateur Python constitue le contrôle de référence.

### Pré-soutenances en ligne
Les pré-soutenances ne mobilisent aucune salle : room_id vaut null. Les disponibilités, occupations et plafonds des salles concernent seulement les soutenances finales. Les enseignants et étudiants doivent rester disponibles et ne peuvent participer à deux séances simultanées. Des jurys distincts peuvent tenir plusieurs pré-soutenances en parallèle.

Tous les champs numériques sont écrits comme des entiers JSON, sans point décimal ni notation exponentielle. Ne pas mélanger les versions 3 et 4 des instances, solutions et outils.

La capacité des salles ne constitue pas une donnée ni une contrainte du projet.