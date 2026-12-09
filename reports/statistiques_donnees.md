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
| **Changements (paires de versions)** | **1 513** |

## Étiquettes automatiques

| Groupe | important | bruit | incertain | Total |
|---|---|---|---|---|
| **cible** (CIR, CII, CICo, JEI) | 99 | 26 | 2 | 127 |
| entraînement (reste de la série BIC) | 1 016 | 302 | 68 | 1 386 |
| **Total** | 1 115 | 328 | 70 | 1 513 |

| Origine de l'étiquette | Nombre |
|---|---|
| Actualité doctrinale liée | 996 |
| Nouveau document annoncé par une actualité | 119 |
| Même jour qu'une mise à niveau formelle | 259 |
| Texte identique après normalisation | 69 |
| Aucune actualité trouvée (incertain) | 70 |

## Niveau suggéré (à vérifier par l'annotation)

| Niveau | Tout le dataset | Groupe cible |
|---|---|---|
| critique | 888 | 93 |
| informatif | 247 | 6 |
| bruit | 328 | 26 |
| à annoter | 50 | 2 |

Le niveau « critique » est surestimé : il suffit d'un chiffre avec une unité (%, €, ans)
ou d'un mot comme « à compter du » dans le diff. La séparation critique / informatif
doit venir du jeu « or » annoté à la main.

## Dispositifs (un changement peut en avoir plusieurs)

| CIR | CII | CICo | JEI |
|---|---|---|---|
| 146 | 53 | 64 | 66 |

## Découpage temporel

| Split | Changements | Période |
|---|---|---|
| train | 1 072 | jusqu'au 9 mars 2021 |
| validation | 216 | 10 mars 2021 → 30 mai 2024 |
| test | 225 | après le 30 mai 2024 |

## Contrôles qualité

- Fuite de l'étiquette : **0**. Les lignes « Actualité liée : … » présentes dans le texte des
  versions sont retirées du diff (gardées dans la colonne `actu_liee_version`).
- Les numéros de paragraphe seuls (« 1 », « 10 ») sont retirés du diff.
- Changements « important » avec un diff vide : **0**.
- Similarité médiane : 0,78 pour les mises à niveau formelles, 0,68 pour les changements doctrinaux.
- Bruit d'étiquetage connu : une version publiée le même jour qu'une mise à niveau formelle peut
  contenir un vrai ajout de fond. C'est pour ça que l'évaluation se fait sur le jeu « or ».

## Conséquences pour le modèle

1. **Entraîner** le classifieur important / bruit sur les 1 318 changements étiquetés hors « incertain »
   (tout le BOFiP BIC), puis **évaluer** sur le groupe cible et le split test.
2. Les classes sont déséquilibrées (1 115 important contre 328 bruit) : utiliser `class_weight="balanced"`
   et le F1 macro.
3. Annoter à la main environ 300 changements (dont les 127 du groupe cible) pour le niveau
   critique / informatif / bruit.
