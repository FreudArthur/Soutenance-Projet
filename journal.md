# Journal des démarches

Ce qui a été essayé, pourquoi, et ce qu'on a gardé. Sert pour la section « méthodes » et « analyse des échecs » du rapport.

## Méthode de référence : glouton

### Version 1 : premier jury dans l'ordre des identifiants

- Étudiants triés du plus contraint au moins contraint : admissibles d'abord, puis nombre de moments de finale, nombre de jurys, nombre de moments de pré, identifiant.
- Pour chaque étudiant, jurys essayés dans l'ordre fixe (tri par identifiant). Premier jury pour lequel la pré **et** la finale trouvent une place.
- Premier moment compatible (le plus tôt), puis première salle compatible.

Résultat : 25 instances complètes sur 30. Échecs sur medium_03 (4 étudiants), large_01 (2), large_03 (4), large_06 (1), large_09 (3).

Diagnostic : tous les étudiants en échec sont des admissibles dont l'encadrant (T003, T006 ou T009) est saturé en finale. Ces enseignants, en tête de liste, ont été choisis comme président dans beaucoup d'autres finales. Exemple medium_03 : T003 peut faire 12 finales (plafond 3 × 4 jours), il en a présidé 10 et en devait 5 comme rapporteur. Il n'avait plus de place pour ses propres étudiants.

### Version 2 (retenue) : jurys les moins chargés d'abord

Seul changement : pour chaque étudiant, ses jurys possibles sont retriés juste avant la recherche, par charge actuelle (séances du président + séances de l'examinateur), puis par identifiant pour départager.

Résultat : 30 instances complètes sur 30, toutes validées par validator.py. Temps maximal environ 3 s (large_10).

Idée testée et écartée : réserver la capacité de finale de chaque encadrant pour ses étudiants restants. 26 instances complètes sur 30 seulement.

Effet secondaire : les jurys sont plus étalés, ce qui limite l'écart de charge (`teacher_load_range` = 3 sur small_01).

Premières métriques (dans l'ordre du sujet) :

| Instance | presence_days | idle_slots | load_range | group_breaks | jury_pairs |
|---|---|---|---|---|---|
| small_01 | 42 | 29 | 3 | 8 | 12 |
| medium_03 | 107 | 82 | 11 | 36 | 38 |
| large_01 | 226 | 219 | 7 | 97 | 82 |

Ces valeurs sont des essais de mise au point, pas les résultats de la campagne finale.
