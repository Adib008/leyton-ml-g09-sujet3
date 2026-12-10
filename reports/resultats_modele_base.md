# Résultats du modèle de base (important / bruit)

Données : 1436 changements étiquetés (1110 important, 326 bruit). Les cas « incertain » sont exclus.

## A. Découpage train / validation / test (aucun document partagé)

Train : 1024 · validation : 205 · test : 207

| Méthode                        |   F1 macro |   Précision important |   Rappel important |   Précision bruit |   Rappel bruit |
|:-------------------------------|-----------:|----------------------:|-------------------:|------------------:|---------------:|
| Classe majoritaire             |      0.436 |                 0.773 |              1     |             0     |          0     |
| Règle similarité (seuil 0.98)  |      0.556 |                 0.796 |              1     |             1     |          0.128 |
| Taille du changement seule     |      0.528 |                 0.788 |              0.744 |             0.268 |          0.319 |
| TF-IDF + régression logistique |      0.61  |                 0.819 |              0.85  |             0.415 |          0.362 |

Matrice de confusion du modèle TF-IDF sur le test (lignes = vrai, colonnes = prédit) :

|                |   prédit bruit |   prédit important |
|:---------------|---------------:|-------------------:|
| vrai bruit     |             17 |                 30 |
| vrai important |             24 |                136 |

Sur la partie CIR/CII/CICo/JEI du test (5 changements) : F1 macro = 1.000. Échantillon très petit : chiffre indicatif seulement.

## B. Apprendre sur le reste du BIC, tester sur CIR/CII/CICo/JEI

Train : 1109 · validation : 202 · test (cible) : 125 (99 important, 26 bruit)

| Méthode                        |   F1 macro |   Précision important |   Rappel important |   Précision bruit |   Rappel bruit |
|:-------------------------------|-----------:|----------------------:|-------------------:|------------------:|---------------:|
| Classe majoritaire             |      0.442 |                 0.792 |              1     |             0     |          0     |
| Règle similarité (seuil 0.84)  |      0.523 |                 0.804 |              0.747 |             0.242 |          0.308 |
| Taille du changement seule     |      0.583 |                 0.835 |              0.768 |             0.324 |          0.423 |
| TF-IDF + régression logistique |      0.632 |                 0.843 |              0.869 |             0.435 |          0.385 |

## C. Validation croisée en 5 parties (groupées par document)

| Méthode                        |   F1 macro moyen |   Écart-type |
|:-------------------------------|-----------------:|-------------:|
| Classe majoritaire             |            0.436 |        0.001 |
| Règle similarité               |            0.599 |        0.035 |
| Taille du changement seule     |            0.572 |        0.034 |
| TF-IDF + régression logistique |            0.675 |        0.058 |

## Ce que le modèle TF-IDF a appris (découpage A)

Indices qui poussent vers **bruit** : `cf boi`, `cf`, `chapitre cf`, `similarite`, `section cf`, `amt`, `bic amt`, `titre cf`, `chapitre boi`, `titre boi`, `chapitre`, `boi bic`, `bic champ`, `50`, `champ`

Indices qui poussent vers **important** : `de`, `du`, `au`, `base`, `bic base`, `31`, `nb_mots_critiques`, `aux`, `article`, `délai`, `31 décembre`, `les`, `bis`, `base 100`, `des`

## Erreurs

54 erreurs sur le test du découpage A, listées dans `reports/erreurs_modele_base.csv` pour l'analyse (certaines viennent d'étiquettes automatiques fausses).
