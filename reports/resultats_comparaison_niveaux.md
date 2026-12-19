# Comparaison des approches : critique / informatif / bruit

Généré par `python src/modeles/02_comparaison_niveaux.py`.

## Données

- Entraînement : 241 lignes du jeu « or » final (155 sans aucun document présent dans la référence).
- Référence : 60 lignes annotées à l'aveugle avec la grille d'impact (46 documents), jamais utilisées pour apprendre.

## A. Validation croisée sur l'entraînement (moyenne ± écart-type)

| Approche                                  | F1 macro      | Kappa         | Rappel critique   |
|:------------------------------------------|:--------------|:--------------|:------------------|
| 1. Classe majoritaire                     | 0.205 ± 0.003 | 0.000 ± 0.000 | 0.000 ± 0.000     |
| 2. Règles v2                              | 0.604 ± 0.051 | 0.387 ± 0.068 | 0.655 ± 0.130     |
| 3. TF-IDF diff + LR                       | 0.587 ± 0.069 | 0.374 ± 0.099 | 0.393 ± 0.184     |
| 4. Modèle enrichi                         | 0.648 ± 0.062 | 0.469 ± 0.071 | 0.450 ± 0.211     |
| 5. Hybride (enrichi + règles)             | 0.623 ± 0.077 | 0.430 ± 0.085 | 0.422 ± 0.212     |
| 6. Prudent (critique si modèle OU règles) | 0.624 ± 0.093 | 0.419 ± 0.137 | 0.739 ± 0.156     |

Origine des étiquettes d'entraînement : grille_reannotation_regles (193), grille_reannotation (48).
Si des lignes portent le niveau des règles, celles-ci sont avantagées dans cette
validation croisée : seule l'évaluation B est juste pour elles.

## B. Évaluation finale sur les 60 lignes de référence

| Approche                                  | Entraînement   |   F1 macro |   Kappa |   Exactitude |   Rappel critique |   Précision critique | IC 95 % F1    |
|:------------------------------------------|:---------------|-----------:|--------:|-------------:|------------------:|---------------------:|:--------------|
| 1. Classe majoritaire                     | complet (241)  |      0.19  |   0     |        0.4   |             0     |                0     | [0.15 ; 0.23] |
| 2. Règles v2                              | complet (241)  |      0.593 |   0.399 |        0.6   |             0.81  |                0.607 | [0.47 ; 0.72] |
| 3. TF-IDF diff + LR                       | complet (241)  |      0.552 |   0.298 |        0.55  |             0.524 |                0.579 | [0.42 ; 0.67] |
| 4. Modèle enrichi                         | complet (241)  |      0.608 |   0.39  |        0.6   |             0.429 |                0.562 | [0.49 ; 0.72] |
| 5. Hybride (enrichi + règles)             | complet (241)  |      0.61  |   0.391 |        0.6   |             0.524 |                0.55  | [0.49 ; 0.72] |
| 6. Prudent (critique si modèle OU règles) | complet (241)  |      0.661 |   0.502 |        0.667 |             0.905 |                0.576 | [0.54 ; 0.77] |
| 1. Classe majoritaire                     | strict (155)   |      0.19  |   0     |        0.4   |             0     |                0     | [0.15 ; 0.23] |
| 2. Règles v2                              | strict (155)   |      0.593 |   0.399 |        0.6   |             0.81  |                0.607 | [0.47 ; 0.72] |
| 3. TF-IDF diff + LR                       | strict (155)   |      0.486 |   0.212 |        0.5   |             0.333 |                0.5   | [0.35 ; 0.62] |
| 4. Modèle enrichi                         | strict (155)   |      0.625 |   0.409 |        0.617 |             0.381 |                0.571 | [0.50 ; 0.73] |
| 5. Hybride (enrichi + règles)             | strict (155)   |      0.627 |   0.413 |        0.617 |             0.524 |                0.688 | [0.50 ; 0.74] |
| 6. Prudent (critique si modèle OU règles) | strict (155)   |      0.691 |   0.523 |        0.683 |             0.857 |                0.562 | [0.57 ; 0.80] |

« strict » : aucune autre version d'un document de la référence n'est vue à
l'entraînement. C'est l'évaluation la plus honnête.

Critère de choix fixé à l'avance : un rappel critique d'au moins 80% (exigence métier), puis le meilleur F1 macro, en
entraînement strict.

**Approche retenue : 6. Prudent (critique si modèle OU règles)**

### Matrice de confusion – approche retenue (strict)

|                 |   prédit critique |   prédit informatif |   prédit bruit |
|:----------------|------------------:|--------------------:|---------------:|
| vrai critique   |                18 |                   2 |              1 |
| vrai informatif |                11 |                  11 |              2 |
| vrai bruit      |                 3 |                   0 |             12 |

### Matrice de confusion – règles v2

|                 |   prédit critique |   prédit informatif |   prédit bruit |
|:----------------|------------------:|--------------------:|---------------:|
| vrai critique   |                17 |                   3 |              1 |
| vrai informatif |                 9 |                   9 |              6 |
| vrai bruit      |                 2 |                   3 |             10 |

## Ce que le modèle enrichi a appris (variables au poids le plus fort)

- **critique** : `nb_mots_critiques` (0.39), `nb_nombres_modifies` (0.38), `mot:a_decembre` (0.38), `log_mots_fond` (0.37), `mot:s_des` (0.33), `mot:a_de a_finances` (0.32), `mot:a_finances a_pour` (0.3), `actu:des frais` (0.3), `actu:des seuils` (0.29), `actu:seuils` (0.29), `mot:a_n a_du` (0.28), `actu:supplémentaires` (0.28)
- **informatif** : `log_mots_fond` (0.9), `actu:et de` (0.34), `actu:publique` (0.33), `actu:consultation` (0.33), `actu:consultation publique` (0.33), `actu:précisions` (0.3), `mot:a_europeenne` (0.28), `mot:a_x` (0.26), `mot:a_etre` (0.24), `mot:a_union a_europeenne` (0.24), `mot:a_societe` (0.23), `actu:de` (0.23)
- **bruit** : `actu:commentaires` (0.55), `nb_lignes_supprimees` (0.45), `actu:sans nouveauté` (0.42), `actu:nouveauté doctrinale` (0.42), `actu:nouveauté` (0.42), `actu:doctrinale` (0.42), `actu:sans` (0.41), `actu:modifiés sans` (0.41), `actu:modifiés` (0.41), `actu:commentaires modifiés` (0.41), `mot:a_cerfa` (0.38), `mot:a_i a_a` (0.37)

Les 19 erreurs de l'approche retenue sont dans `reports/erreurs_comparaison_niveaux.csv`.

## Lecture des résultats

1. **Règles : validation croisée 0.604, référence 0.59.** Avec la première version du jeu « or »
   (193 lignes au niveau des règles), la validation croisée donnait 0,87 aux règles :
   elle les surestimait. Depuis la ré-annotation avec la grille, les deux mesures
   concordent, ce qui confirme que le bruit d'étiquettes faussait la validation croisée.
2. **Le modèle enrichi bat le modèle de base** (F1 strict 0.62 contre 0.49) :
   regarder seulement les mots réellement modifiés et le titre de l'actualité aide
   beaucoup plus que lire tout le diff.
3. **L'approche retenue attrape 18 changements critiques sur 21**, mais
   classe aussi 14 changements non critiques en « critique » (fausses alertes).
   Pour Leyton, une fausse alerte coûte quelques minutes de lecture à un consultant ;
   un critique raté peut coûter un redressement fiscal à un client.
4. **Confusion principale : informatif / critique.** C'est la frontière la plus fine
   (une précision de la doctrine ou une vraie nouvelle règle ?). C'est là qu'un LLM
   guidé par la grille d'impact peut apporter le plus (prochaine étape).

## Limites

- 60 lignes de référence : les intervalles de confiance sont larges ; une différence
  de quelques points de F1 entre deux approches n'est pas significative.
- Toutes les étiquettes viennent de la grille d'impact appliquée par l'assistant IA du
  groupe, pas d'un expert fiscal : une validation humaine reste souhaitable.
