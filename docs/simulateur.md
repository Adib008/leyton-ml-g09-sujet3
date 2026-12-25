# Simulateur d'impact – moteur de calcul (étape 1)

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## 1. Le but

Transformer un changement de doctrine en **euros pour le client** : « ce changement fait perdre
X € de crédit d'impôt à ce client ». C'est le métier de Leyton (CIR, CII, JEI) et le lien entre
notre veille (détection des changements) et la décision du consultant.

## 2. Le principe : des règles datées et sourcées

Les règles ne sont pas écrites dans le code. Elles sont des **données** :
`data/regles/regles_cir_cii.json`. Chaque régime a :

- une période (dépenses exposées du … au …) ;
- ses paramètres (forfait, taux, plafonds, dépenses éligibles) ;
- pour chaque paramètre, **la phrase source et le BOI**, avec un statut :
  `verifie` (lu dans la source) ou `a_confirmer`.

Quand la veille détecte un nouveau changement critique, on ajoute un régime au fichier, sans
toucher au moteur.

| Régime | Période | Forfait personnel | Jeunes docteurs | Brevets / veille |
|---|---|---|---|---|
| CIR 2015 – 2019 | 01/01/2015 – 31/12/2019 | 50 % | double + forfait 200 % | éligibles (veille ≤ 60 000 €) |
| CIR 2020 – 2025 | 01/01/2020 – 14/02/2025 | 43 % | double + forfait 200 % | éligibles |
| CIR LF 2025 | depuis le 15/02/2025 | 40 % | régime supprimé | exclus |

Taux du CIR : 30 % jusqu'à 100 M€ de dépenses, 5 % au-delà, 50 % dans les DOM.
Amortissements : 75 % de forfait de fonctionnement. Sous-traitance : 2 M€ (lien de dépendance)
ou 10 M€.

| Régime CII | Période | Taux | DOM | Fonctionnement |
|---|---|---|---|---|
| CII 2015 – 2022 | 2015 – 2022 | 20 % | 40 % | inclus (forfait du CIR) |
| CII 2023 – 2024 | 2023 – 2024 | 30 % *(à confirmer)* | 60 % | non |
| CII LF 2025 | 2025 – 2027 | 20 % | 60 % | non |

Plafond CII : 400 000 € de dépenses par an. Réservé aux PME.

## 3. Ce que fait le moteur (`src/simulateur/moteur.py`)

| Fonction | Rôle |
|---|---|
| `calculer(client, date)` | CIR et CII d'un client pour des dépenses exposées à cette date, poste par poste, avec la règle et la source de chaque ligne |
| `comparer(client, date_avant, date_apres)` | Impact d'un changement de règles sur le même profil de dépenses |
| `evolution(client, dates)` | Crédit du même client selon les règles de chaque date (pour la frise) |

Exemple (start-up fictive, mêmes dépenses en 2024 et en 2025) :

| | Règles 2020 – 14/02/2025 | Règles LF 2025 |
|---|---|---|
| CIR | 420 900 € | 333 600 € |
| CII | 51 000 € | 34 000 € |
| **Total** | **471 900 €** | **367 600 €** |

Impact de la loi de finances 2025 : **−104 300 €** (forfait 43 % → 40 %, fin du régime jeunes
docteurs, brevets et veille exclus, CII 30 % → 20 %).

## 4. Tests (`tests/test_simulateur.py`, 14 tests)

- Exemples chiffrés du BOFiP : `1 000 000 × 43 % = 430 000 €`, `200 000 × 75 % = 150 000 €`.
- Changement de forfait exactement aux dates prévues (31/12/2019, 01/01/2020, 14/02/2025,
  15/02/2025).
- Taux réduit au-delà de 100 M€ : 100 M€ × 30 % + 200 M€ × 5 % = 40 M€.
- Effets de la loi de finances 2025 : brevets, veille, jeunes docteurs.
- Plafonds (sous-traitance, CII, veille), subventions, PME, montants négatifs refusés.
- Les régimes se suivent sans trou ni chevauchement.

## 5. Limites (à dire à l'oral)

- C'est une **estimation indicative** : le calcul officiel reste la déclaration n° 2069-A-SD.
- Simplifications : plafonds de sous-traitance actuels appliqués à toutes les années, pas de
  doublement des dépenses confiées aux organismes publics (supprimé en 2022), pas de calcul pour
  la Corse, pas d'exonérations sociales JEI (prévues à l'étape suivante).
- Deux points `a_confirmer` : le taux du CII de 30 % en 2023-2024 et le plafond de veille de
  60 000 €. impots.gouv.fr date la baisse du CII au 16/02/2025, le BOFiP au 01/01/2025 :
  le simulateur suit le BOFiP, opposable à l'administration.

## Modules ajoutés (décembre 2026)

| Module | Rôle | Rapport produit |
|---|---|---|
| `portefeuille.py` | Impact des lois de finances 2020, 2023 et 2025 sur 25 clients fictifs | `reports/impact_portefeuille.md` |
| `lien_veille.py` | Donne à chaque alerte critique son impact en euros (si les règles changent entre les deux versions du texte) | `reports/alertes_avec_impact.md` |
| `verificateur_risque.py` | Compare la déclaration du client au calcul et signale ce qu'un contrôle fiscal relèverait | `reports/risque_controle.md` |
| `note_client.py` | Note d'impact HTML par client (export PDF par le navigateur), à valider par le consultant | `reports/notes_clients/` |

Commandes :

```
python -m src.simulateur.portefeuille
python -m src.simulateur.lien_veille
python -m src.simulateur.verificateur_risque
python -m src.simulateur.note_client
```

Règle importante : aucun envoi automatique au client. Le simulateur et le vérificateur
aident le consultant ; la décision et la validation restent humaines.
