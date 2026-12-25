# Apprentissage actif : 218 changements annotés en plus

Généré par `python src/modeles/04_apprentissage_actif.py`.

## Ce qui a été fait

- **Lot « incertitude »** : les 150 changements non annotés où le modèle hésitait le plus (petit écart entre ses deux meilleures classes, ou désaccord avec les règles), 3 au plus par document.
- **Lot « domaine_leyton »** : les 68 changements non annotés liés au CIR, CII, CICo ou JEI.
- Annotation avec la même grille d'impact (méthode B), une justification par ligne (`data/annotation/apprentissage_actif.csv`). Vérification par l'équipe en cours.
- Aucun changement ne vient d'un document des 60 lignes de référence.

Répartition des étiquettes :

| lot            |   bruit |   critique |   informatif |   All |
|:---------------|--------:|-----------:|-------------:|------:|
| domaine_leyton |      22 |         28 |           18 |    68 |
| incertitude    |      56 |         55 |           39 |   150 |
| All            |      78 |         83 |           57 |   218 |

Accord de ces étiquettes avec le modèle : 42% ; avec les règles : 52%. Ce sont bien des cas difficiles.

## Résultats

CV : validation croisée sur l'ancien entraînement (5 parties groupées par document, 3 répétitions) ; les lignes ajoutées ne sont jamais dans la partie de test. Réf. : une seule évaluation sur les 60 lignes de référence (entraînement strict).

| Configuration                                    |   Lignes ajoutées |   CV F1 |   CV rappel critique |   Réf. F1 |   Réf. rappel critique |   Réf. précision critique |
|:-------------------------------------------------|------------------:|--------:|---------------------:|----------:|-----------------------:|--------------------------:|
| Ancien entraînement seul (modèle en production)  |                 0 |   0.619 |                0.722 |     0.691 |                  0.857 |                     0.562 |
| + 68 changements CIR / CII / CICo / JEI          |                68 |   0.589 |                0.745 |     0.704 |                  0.857 |                     0.6   |
| + 150 changements « incertains » (autres impôts) |               150 |   0.585 |                0.717 |     0.61  |                  0.81  |                     0.586 |
| + les 218 changements                            |               218 |   0.577 |                0.744 |     0.667 |                  0.81  |                     0.607 |

## Conclusion

- Les 150 changements « incertains » viennent surtout d'autres impôts (BIC général, TVA…) : ils **n'aident pas** sur les textes du CIR, du CII et de la JEI, qui sont ceux de la référence.
- Les 68 changements du domaine donnent un petit gain sur la référence, mais **pas en validation croisée** : l'écart reste dans la marge d'erreur (IC 95 % du F1 d'environ ±0,12).
- Décision : **le modèle en production ne change pas**. Les 218 étiquettes sont gardées pour la suite (vérification par l'équipe, puis nouvel essai).
- Leçon : la limite vient de la difficulté de la tâche (réécriture ou vraie règle nouvelle dans le même texte) et du petit nombre d'exemples du domaine, pas de l'algorithme.

## Autres pistes testées (validation croisée, même protocole)

| Piste | F1 (rappel critique ≥ 0,80) |
|---|---|
| Modèle actuel « Prudent » | 0,62 |
| Indices du titre de la loi, %, €, famille du texte | 0,61 |
| TF-IDF sur les caractères | 0,61 |
| Seuil de décision réglé à la place de la règle « ou » | 0,61 |
| Auto-apprentissage sur 1 087 changements non annotés | 0,61 |
| Indices de « changement de sens » (taux, dates, montants, mots « supprimé », « désormais ») | 0,60 |
| Forêt aléatoire, gradient boosting, mélange de modèles | 0,55 à 0,62 |

Aucune piste ne dépasse le modèle actuel de plus que la variation normale (±0,05).
