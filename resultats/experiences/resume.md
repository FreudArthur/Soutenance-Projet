# Partie libre : résumé

## Meilleur coût officiel à 60 s et après 20 min

| Instance | Méthode | À 60 s | Après 20 min |
| --- | --- | --- | --- |
| small_01 | recuit | 163 | 122 |
| small_01 | cpsat | 318 | 221 |
| medium_03 | recuit | 802 | 471 |
| medium_03 | cpsat | 877 | 876 |
| large_01 | recuit | 1973 | 1040 |
| large_01 | cpsat | 1980 | 1974 |

## Poids : médianes des 3 graines

| Instance | Poids | teacher_presence_days | teacher_idle_slots | teacher_load_range | supervisor_group_breaks | distinct_jury_pairs | Coût officiel |
| --- | --- | --- | --- | --- | --- | --- | --- |
| small_01 | temps_perdu (5,3,2,1,1) | 24 | 3 | 8 | 3 | 6 | 154 |
| small_01 | egal (1,1,1,1,1) | 23 | 0 | 7 | 0 | 4 | 133 |
| small_01 | equite (5,3,10,1,1) | 32 | 0 | 2 | 5 | 7 | 176 |
| small_01 | equite_forte (5,3,30,1,1) | 33 | 2 | 2 | 4 | 9 | 188 |
| medium_03 | temps_perdu (5,3,2,1,1) | 84 | 6 | 13 | 34 | 31 | 529 |
| medium_03 | egal (1,1,1,1,1) | 87 | 3 | 14 | 17 | 19 | 508 |
| medium_03 | equite (5,3,10,1,1) | 88 | 4 | 11 | 34 | 31 | 539 |
| medium_03 | equite_forte (5,3,30,1,1) | 87 | 8 | 10 | 33 | 33 | 545 |
| large_01 | temps_perdu (5,3,2,1,1) | 190 | 27 | 18 | 86 | 83 | 1236 |
| large_01 | egal (1,1,1,1,1) | 213 | 11 | 14 | 59 | 71 | 1256 |
| large_01 | equite (5,3,10,1,1) | 200 | 21 | 11 | 73 | 86 | 1244 |
| large_01 | equite_forte (5,3,30,1,1) | 201 | 20 | 8 | 70 | 88 | 1239 |
