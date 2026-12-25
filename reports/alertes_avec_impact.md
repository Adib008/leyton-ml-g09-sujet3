# Alertes critiques et impact en euros

> Estimation indicative fondée sur la doctrine publiée (BOFiP). Elle ne remplace ni la déclaration n° 2069-A-SD ni l'analyse d'un consultant.

- Alertes critiques (historique du BOFiP depuis 2012) : **774**
- Alertes chiffrées par le simulateur : **24**
- Portefeuille utilisé : 25 clients fictifs (data/fictive/portefeuille_clients.csv)

## Alertes chiffrées, regroupées par changement de règles

Plusieurs textes du BOFiP sont mis à jour pour une même loi : on les regroupe.

| Changement de règles | Textes concernés | Exemple | Clients touchés | Impact portefeuille | Client le plus touché |
|---|---|---|---|---|---|
| CIR_2015_2019 -> CIR_2025 ; CII_2015_2022 -> CII_2025 | 4 | BOI-BIC-RICI-10-10-20 (2016-07-06 → 2025-08-13) | 25 | -6 340 588 € | Client fictif 05 (-2 066 062 €) |
| CIR_2020_2025 -> CIR_2025 ; CII_2023_2024 -> CII_2025 | 3 | BOI-BIC-RICI-10-10-20-30 (2023-04-13 → 2025-08-13) | 25 | -4 417 042 € | Client fictif 05 (-1 314 705 €) |
| CIR_2020_2025 -> CIR_2025 ; CII_2015_2022 -> CII_2025 | 5 | BOI-BIC-RICI-10-10-10 (2021-07-13 → 2025-08-13) | 25 | -4 376 532 € | Client fictif 05 (-1 314 705 €) |
| CIR_2015_2019 -> CIR_2020_2025 | 8 | BOI-BIC-RICI-10-10-10-10 (2013-06-24 → 2021-07-13) | 25 | -1 964 055 € | Client fictif 05 (-751 358 €) |
| CIR_2015_2019 -> CIR_2020_2025 ; CII_2015_2022 -> CII_2023_2024 | 2 | BOI-BIC-RICI-10-10-30-10 (2017-04-05 → 2023-04-13) | 25 | -1 923 545 € | Client fictif 05 (-751 358 €) |
| CII_2015_2022 -> CII_2023_2024 | 2 | BOI-BIC-RICI-10-10-10-10 (2021-07-13 → 2024-12-04) | 8 | 40 510 € | Client fictif 01 (11 500 €) |

Quand deux versions d'un texte sont éloignées, l'impact cumule toutes les réformes entre les deux dates (colonne « Changement de règles »).

## Alertes non chiffrées : pourquoi

| Raison | Nombre |
|---|---|
| dispositif non couvert par le simulateur | 691 |
| texte hors calcul du CIR et du CII | 25 |
| pas de changement de taux ou d'assiette entre les deux versions | 21 |
| version antérieure à 2015 (hors période du simulateur) | 9 |
| première version du texte (pas d'avant) | 4 |

Une alerte non chiffrée reste envoyée au consultant : le simulateur ajoute une information, il ne filtre pas les alertes.
