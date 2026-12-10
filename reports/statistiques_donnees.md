# Statistiques du dataset – collecte du 9 décembre 2026

Source : bofip.impots.gouv.fr (historique des versions + actualités), Licence Ouverte 2.0.
Collecte faite dans le navigateur, 0 erreur.

## Volume

| Élément | Nombre |
|---|---|
| Actualités BOFiP (2012 → 2026) | 2 815 |
| dont « mises à niveau au plan formel » | 213 |
| Documents suivis (BIC + rescrits BIC/RES) | 899 |
| Versions de documents | 2 293 |
| **Changements (paires de versions)** | **1 505** |

## Étiquettes automatiques

| Groupe | important | bruit | incertain | Total |
|---|---|---|---|---|
| **cible** (CIR, CII, CICo, JEI) | 99 | 26 | 2 | 127 |
| entraînement (reste de la série BIC) | 1 011 | 300 | 67 | 1 378 |
| **Total** | 1 110 | 326 | 69 | 1 505 |

| Origine de l'étiquette | Nombre |
|---|---|
| Actualité doctrinale liée | 991 |
| Nouveau document annoncé par une actualité | 119 |
| Même jour qu'une mise à niveau formelle | 257 |
| Texte identique après normalisation | 69 |
| Aucune actualité trouvée (incertain) | 69 |

## Niveau suggéré (à vérifier par l'annotation)

| Niveau | Tout le dataset | Groupe cible |
|---|---|---|
| critique | 883 | 93 |
| informatif | 247 | 6 |
| bruit | 326 | 26 |
| à annoter | 49 | 2 |

Le niveau « critique » est surestimé : il suffit d'un chiffre avec une unité (%, €, ans)
ou d'un mot comme « à compter du » dans le diff. La séparation critique / informatif
doit venir du jeu « or » annoté à la main.

## Dispositifs (un changement peut en avoir plusieurs)

| CIR | CII | CICo | JEI |
|---|---|---|---|
| 146 | 53 | 64 | 64 |

## Découpage train / validation / test

Depuis 2022, le BOFiP ne publie plus de « mises à niveau formelles » : tous les exemples
« bruit » datent de 2012 à 2021. Un découpage par date mettrait 0 « bruit » dans le test.
Le découpage est donc **stratifié par classe et groupé par document** (toutes les versions
d'un même document sont dans le même ensemble).

| Split | important | bruit | incertain | Total |
|---|---|---|---|---|
| train | 792 | 232 | 50 | 1 074 |
| validation | 158 | 47 | 9 | 214 |
| test | 160 | 47 | 10 | 217 |

Aucun document n'apparaît dans deux ensembles.

| Année | important | bruit |
|---|---|---|
| 2012–2016 | 408 | 194 |
| 2017–2021 | 355 | 132 |
| 2022–2026 | 347 | 0 |

## Contrôles qualité

- Fuite de l'étiquette : **0**. Les lignes « Actualité liée : … » présentes dans le texte des
  versions sont retirées du diff (gardées dans la colonne `actu_liee_version`).
- Les numéros de paragraphe seuls (« 1 », « 10 ») sont retirés du diff.
- Changements « important » avec un diff vide : **0**.
- Correction : 8 lignes retirées (document `BOI-BIC-RICI-10-60-10`, dont la page mélangeait les versions de deux documents).
- Les documents renommés par l'administration (ex. `BOI-RES-000001` devenu `BOI-RES-TVA-000001`) sont gardés : c'est le même document.
- Les 69 diffs vides correspondent aux versions identiques à des espaces près (étiquette `bruit`).
- Similarité médiane : 0,78 pour les mises à niveau formelles, 0,68 pour les changements doctrinaux.
- Bruit d'étiquetage connu : une version publiée le même jour qu'une mise à niveau formelle peut
  contenir un vrai ajout de fond. C'est pour ça que l'évaluation se fait sur le jeu « or ».

## Conséquences pour le modèle

1. **Entraîner** le classifieur important / bruit sur les 1 436 changements étiquetés hors « incertain »
   (tout le BOFiP BIC), puis **évaluer** sur le groupe cible et le split test.
2. Les classes sont déséquilibrées (1 110 important contre 326 bruit) : utiliser `class_weight="balanced"`
   et le F1 macro.
4. Depuis 2022, presque chaque nouvelle version est un vrai changement : pour la veille
   actuelle, la question utile devient surtout « critique ou informatif ? » et « qui alerter ? ».
3. Annoter à la main environ 300 changements (dont les 127 du groupe cible) pour le niveau
   critique / informatif / bruit.
