# Impact des lois de finances sur le portefeuille (clients fictifs)

> Estimation indicative fondée sur la doctrine publiée (BOFiP). Elle ne remplace ni la déclaration n° 2069-A-SD ni l'analyse d'un consultant.

Portefeuille : **25 clients fictifs** (data/fictive/portefeuille_clients.csv). Pour chaque réforme, les dépenses restent identiques : seul le jeu de règles change.

## Synthèse par réforme

| Réforme | Clients touchés | Perdants | Gagnants | Impact total |
|---|---|---|---|---|
| LF 2020 : forfait de fonctionnement 50 % -> 43 % | 25 / 25 | 25 | 0 | -1 964 055 € |
| LF 2023 : taux du CII 20 % -> 30 %, frais de fonctionnement exclus | 8 / 25 | 1 | 7 | 40 510 € |
| LF 2025 : forfait 40 %, brevets, veille et jeunes docteurs exclus, CII 20 % | 25 / 25 | 25 | 0 | -4 417 042 € |

## LF 2020 : forfait de fonctionnement 50 % -> 43 %

### Clients les plus touchés

| Client | Secteur | Taille | Consultant | Avant | Après | Écart |
|---|---|---|---|---|---|---|
| Client fictif 05 | Énergie | Grand groupe | C01 | 30 081 338 € | 29 329 980 € | -751 358 € |
| Client fictif 03 | Industrie | Grand groupe | C07 | 32 089 125 € | 31 813 342 € | -275 782 € |
| Client fictif 07 | Automobile | Grand groupe | C07 | 33 664 312 € | 33 408 078 € | -256 235 € |
| Client fictif 11 | Numérique | ETI | C04 | 3 039 000 € | 2 933 265 € | -105 735 € |
| Client fictif 14 | Santé | ETI | C05 | 3 604 950 € | 3 505 410 € | -99 540 € |

### Par consultant

| Consultant | Clients | Impact cumulé |
|---|---|---|
| C01 | 5 | -899 862 € |
| C07 | 4 | -598 272 € |
| C04 | 4 | -209 265 € |
| C05 | 4 | -157 675 € |
| C02 | 4 | -55 755 € |
| C03 | 4 | -43 225 € |

## LF 2023 : taux du CII 20 % -> 30 %, frais de fonctionnement exclus

### Clients les plus touchés

| Client | Secteur | Taille | Consultant | Avant | Après | Écart |
|---|---|---|---|---|---|---|
| Client fictif 12 | Santé | PME | C02 | 223 745 € | 223 725 € | -20 € |
| Client fictif 02 | Industrie | ETI | C01 | 1 706 520 € | 1 706 520 € | 0 € |
| Client fictif 03 | Industrie | Grand groupe | C07 | 31 813 342 € | 31 813 342 € | 0 € |
| Client fictif 04 | Énergie | ETI | C01 | 2 160 240 € | 2 160 240 € | 0 € |
| Client fictif 05 | Énergie | Grand groupe | C01 | 29 329 980 € | 29 329 980 € | 0 € |

### Par consultant

| Consultant | Clients | Impact cumulé |
|---|---|---|
| C04 | 4 | 0 € |
| C03 | 4 | 1 550 € |
| C07 | 4 | 2 690 € |
| C02 | 4 | 10 110 € |
| C01 | 5 | 11 500 € |
| C05 | 4 | 14 660 € |

## LF 2025 : forfait 40 %, brevets, veille et jeunes docteurs exclus, CII 20 %

### Clients les plus touchés

| Client | Secteur | Taille | Consultant | Avant | Après | Écart |
|---|---|---|---|---|---|---|
| Client fictif 05 | Énergie | Grand groupe | C01 | 29 329 980 € | 28 015 275 € | -1 314 705 € |
| Client fictif 07 | Automobile | Grand groupe | C07 | 33 408 078 € | 32 492 512 € | -915 565 € |
| Client fictif 14 | Santé | ETI | C05 | 3 505 410 € | 2 756 250 € | -749 160 € |
| Client fictif 20 | Électronique | ETI | C04 | 2 671 485 € | 2 255 700 € | -415 785 € |
| Client fictif 24 | Santé | PME | C02 | 757 320 € | 600 000 € | -157 320 € |

### Par consultant

| Consultant | Clients | Impact cumulé |
|---|---|---|
| C01 | 5 | -1 437 950 € |
| C07 | 4 | -1 106 092 € |
| C05 | 4 | -833 435 € |
| C04 | 4 | -605 985 € |
| C02 | 4 | -298 355 € |
| C03 | 4 | -135 225 € |

## Frise 2019-2025 (mêmes dépenses, règles de chaque année)

| Année | Crédit total du portefeuille |
|---|---|
| 2019 | 117 397 350 € |
| 2020 | 115 433 295 € |
| 2021 | 115 433 295 € |
| 2022 | 115 433 295 € |
| 2023 | 115 473 805 € |
| 2024 | 115 473 805 € |
| 2025 | 111 056 762 € |

## Limites

- Clients et montants fictifs, générés avec une graine fixe (reproductible).
- Les paramètres marqués « a_confirmer » dans data/regles/regles_cir_cii.json restent à vérifier dans le BOFiP.
- Le simulateur ne couvre pas tous les cas (plafonds de frais de défense de brevets, normalisation, CICo, JEI) : voir docs/simulateur.md.
