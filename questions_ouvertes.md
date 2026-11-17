# Questions ouvertes

Décisions à prendre en groupe. On y répond quand on a des premiers résultats, et chaque réponse va dans le rapport avec sa justification.

## Arbitrage entre les critères

Point de départ (proposition de Freud) : priorité à `teacher_presence_days` et `teacher_idle_slots`, parce qu'ils mesurent le temps réellement perdu par les enseignants.

1. Quelle stratégie : lexicographique strict, somme pondérée, ou mixte (présence et attente d'abord, les trois autres pour départager) ?
2. Un jour de présence en plus pour un enseignant vaut combien de créneaux d'attente ? La réponse donne le rapport entre les deux poids.
3. Même question pour les trois autres critères : combien de jours de présence accepte-t-on de perdre pour gagner 1 sur `teacher_load_range`, sur `supervisor_group_breaks`, sur `distinct_jury_pairs` ?
4. Les critères n'ont pas la même échelle (présence en dizaines ou centaines, écart de charge autour de 10). Est-ce qu'on normalise, et comment ?
5. Réduire la présence concentre le travail sur peu d'enseignants et fait monter `teacher_load_range`. Jusqu'où accepte-t-on cette dégradation ? À montrer dans le rapport avec les charges individuelles.

## Modèle

6. Notation commune : 5 variables (moment = jour et créneau regroupés) ou 7 variables (jour et créneau séparés) ? Une seule pour le code, le rapport et les slides.

## Méthode de référence (glouton)

7. Ordre de tri des étudiants : par nombre de jurys possibles, par nombre de créneaux disponibles, ou une combinaison ?
8. Retour arrière : de combien d'étudiants revient-on en arrière au maximum ?

## Recuit simulé

9. Quels mouvements : déplacer une séance, échanger deux créneaux, changer de salle, changer de jury ? En quelle proportion ?
10. Température de départ, vitesse de refroidissement, condition d'arrêt. Noter les essais de réglage à part des résultats finaux.

## Organisation

11. CP-SAT : on le fait ou pas, vu le temps restant ?
12. `visualiseur.html` est absent du dossier. À récupérer, il faut deux plannings commentés.
13. Quelle machine pour la campagne finale, et combien de threads ?
14. Qui fait quoi (à noter pour le bilan des contributions).
