# Comparaison des approches : critique / informatif / bruit

Généré par `python src/modeles/02_comparaison_niveaux.py`.

## Données

- Entraînement : 241 lignes du jeu « or » final (155 sans aucun document présent dans la référence).
- Référence : 60 lignes annotées à l'aveugle avec la grille d'impact (46 documents), jamais utilisées pour apprendre.

## A. Validation croisée sur l'entraînement (moyenne ± écart-type)

| Approche                                  | F1 macro      | Kappa         | Rappel critique   |
|:------------------------------------------|:--------------|:--------------|:------------------|
| 1. Classe majoritaire                     | 0.202 ± 0.006 | 0.000 ± 0.000 | 1.000 ± 0.000     |
| 2. Règles v2                              | 0.870 ± 0.025 | 0.809 ± 0.039 | 0.896 ± 0.063     |
| 3. TF-IDF diff + LR                       | 0.688 ± 0.138 | 0.523 ± 0.207 | 0.752 ± 0.165     |
| 4. Modèle enrichi                         | 0.771 ± 0.069 | 0.643 ± 0.107 | 0.701 ± 0.144     |
| 5. Hybride (enrichi + règles)             | 0.858 ± 0.060 | 0.790 ± 0.083 | 0.885 ± 0.071     |
| 6. Prudent (critique si modèle OU règles) | 0.836 ± 0.050 | 0.754 ± 0.076 | 0.925 ± 0.063     |

Attention : 193 lignes d'entraînement ont le niveau des règles. Les règles sont donc
avantagées dans cette validation croisée : seule l'évaluation B est juste pour elles.

## B. Évaluation finale sur les 60 lignes de référence

| Approche                                  | Entraînement   |   F1 macro |   Kappa |   Exactitude |   Rappel critique |   Précision critique | IC 95 % F1    |
|:------------------------------------------|:---------------|-----------:|--------:|-------------:|------------------:|---------------------:|:--------------|
| 1. Classe majoritaire                     | complet (241)  |      0.173 |   0     |        0.35  |             1     |                0.35  | [0.13 ; 0.21] |
| 2. Règles v2                              | complet (241)  |      0.593 |   0.399 |        0.6   |             0.81  |                0.607 | [0.47 ; 0.72] |
| 3. TF-IDF diff + LR                       | complet (241)  |      0.527 |   0.258 |        0.517 |             0.571 |                0.462 | [0.39 ; 0.66] |
| 4. Modèle enrichi                         | complet (241)  |      0.646 |   0.444 |        0.633 |             0.524 |                0.647 | [0.52 ; 0.76] |
| 5. Hybride (enrichi + règles)             | complet (241)  |      0.63  |   0.447 |        0.633 |             0.81  |                0.63  | [0.50 ; 0.76] |
| 6. Prudent (critique si modèle OU règles) | complet (241)  |      0.647 |   0.476 |        0.65  |             0.857 |                0.581 | [0.52 ; 0.77] |
| 1. Classe majoritaire                     | strict (155)   |      0.173 |   0     |        0.35  |             1     |                0.35  | [0.13 ; 0.21] |
| 2. Règles v2                              | strict (155)   |      0.593 |   0.399 |        0.6   |             0.81  |                0.607 | [0.47 ; 0.72] |
| 3. TF-IDF diff + LR                       | strict (155)   |      0.479 |   0.207 |        0.483 |             0.667 |                0.438 | [0.35 ; 0.60] |
| 4. Modèle enrichi                         | strict (155)   |      0.631 |   0.418 |        0.617 |             0.571 |                0.632 | [0.49 ; 0.74] |
| 5. Hybride (enrichi + règles)             | strict (155)   |      0.583 |   0.372 |        0.583 |             0.762 |                0.571 | [0.45 ; 0.70] |
| 6. Prudent (critique si modèle OU règles) | strict (155)   |      0.629 |   0.452 |        0.633 |             0.857 |                0.562 | [0.50 ; 0.74] |

« strict » : aucune autre version d'un document de la référence n'est vue à
l'entraînement. C'est l'évaluation la plus honnête.

Critère de choix fixé à l'avance : un rappel critique d'au moins 80% (exigence métier), puis le meilleur F1 macro, en
entraînement strict.

**Approche retenue : 6. Prudent (critique si modèle OU règles)**

### Matrice de confusion – approche retenue (strict)

|                 |   prédit critique |   prédit informatif |   prédit bruit |
|:----------------|------------------:|--------------------:|---------------:|
| vrai critique   |                18 |                   2 |              1 |
| vrai informatif |                12 |                   8 |              4 |
| vrai bruit      |                 2 |                   1 |             12 |

### Matrice de confusion – règles v2

|                 |   prédit critique |   prédit informatif |   prédit bruit |
|:----------------|------------------:|--------------------:|---------------:|
| vrai critique   |                17 |                   3 |              1 |
| vrai informatif |                 9 |                   9 |              6 |
| vrai bruit      |                 2 |                   3 |             10 |

## Ce que le modèle enrichi a appris (variables au poids le plus fort)

- **critique** : `nb_taux_modifies` (1.35), `log_mots_fond` (1.33), `nb_mots_critiques` (0.72), `a_une_actu` (0.3), `mot:a_janvier` (0.28), `actu:déclarations` (0.28), `actu:nouveau` (0.27), `mot:a_er a_janvier` (0.27), `mot:a_er` (0.27), `mot:s_les s_les` (0.25), `mot:a_n a_du` (0.24), `actu:au` (0.24)
- **informatif** : `log_mots_fond` (1.01), `est_rescrit` (0.45), `nb_lignes_supprimees` (0.3), `actu:sociétés` (0.26), `similarite` (0.25), `mot:a_c` (0.24), `mot:a_cir` (0.24), `actu:aux` (0.22), `actu:relatives aux` (0.22), `actu:relatives` (0.21), `mot:s_p` (0.21), `actu:du` (0.21)
- **bruit** : `actu:doctrinale` (0.43), `actu:nouveauté doctrinale` (0.43), `actu:nouveauté` (0.43), `actu:sans nouveauté` (0.43), `actu:modifiés sans` (0.41), `actu:sans` (0.41), `actu:modifiés` (0.41), `actu:commentaires modifiés` (0.41), `actu:commentaires` (0.37), `actu:values` (0.35), `est_rescrit` (0.35), `mot:a_cerfa a_n` (0.31)

Les 22 erreurs de l'approche retenue sont dans `reports/erreurs_comparaison_niveaux.csv`.

## Lecture des résultats

1. **La validation croisée surestime les règles** (F1 0.870 contre 0.59 sur la référence) : 193 lignes d'entraînement portent le niveau
   des règles. Sans les 60 lignes annotées à l'aveugle, on aurait cru les règles
   excellentes.
2. **Le modèle enrichi bat le modèle de base** (F1 strict 0.63 contre 0.48) :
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
- Les étiquettes d'entraînement viennent en partie des règles (environ 25 % d'erreurs
  estimées sur ces lignes) : le modèle apprend aussi une partie de leurs erreurs.
