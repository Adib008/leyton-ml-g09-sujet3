# Jeu « or » final : 301 changements avec un niveau fiable

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## 1. Ce qui a été fait

L'audit (`reports/audit_double_annotation.md`) a montré que les règles sont fiables quand leur
confiance est haute ou moyenne (environ 75 % d'accord avec la grille d'impact), mais pas quand
elle est basse (15 %).

Les **61 lignes de confiance basse** ont donc été traitées avec la grille d'impact :

- 13 étaient déjà dans l'audit à l'aveugle (elles gardent le niveau de l'audit) ;
- **48 ont été ré-annotées** une par une, en lisant les mots réellement ajoutés ou supprimés,
  avec une justification courte (`data/annotation/reannotation_methode_b.csv`).

Sur ces 48 lignes, la grille est d'accord avec les règles seulement **40 %** du temps. Cela
confirme que ces lignes devaient être corrigées.

| Règles → / Grille ↓ | bruit | critique | informatif |
|---|---|---|---|
| **bruit** | 3 | 1 | 3 |
| **critique** | 0 | 6 | 10 |
| **informatif** | 8 | 7 | 10 |

L'erreur la plus fréquente : des changements critiques **sans actualité liée** (par exemple
l'extension de la territorialité du CIR par la loi de finances 2014, ou la mise à jour des taux
d'intérêt déductibles), que les règles laissaient en « informatif ».

## 2. Le jeu final (`data/annotation/jeu_or_final.csv`)

Construit par `python src/annotation/construire_jeu_final.py`.

| Origine du niveau | bruit | critique | informatif | Total |
|---|---|---|---|---|
| Grille, audit à l'aveugle | 15 | 21 | 24 | 60 |
| Grille, ré-annotation | 7 | 16 | 25 | 48 |
| Règles v2, confiance haute | 27 | 71 | 3 | 101 |
| Règles v2, confiance moyenne | 32 | 18 | 42 | 92 |
| **Total** | **81** | **126** | **94** | **301** |

Colonne `usage` :

- `reference` (60 lignes) : on ne les utilise **que pour évaluer** les modèles ;
- `entrainement` (241 lignes) : pour entraîner ou régler les modèles.

## 3. Limites

- La grille a été appliquée par l'assistant IA du groupe, pas par un expert fiscal : une
  validation humaine d'un échantillon reste souhaitable.
- 193 lignes gardent le niveau des règles : environ une sur quatre peut être fausse. C'est du
  « bruit d'étiquette » acceptable pour l'entraînement, mais pas pour l'évaluation : c'est pour
  cela que l'évaluation se fait uniquement sur les 60 lignes de référence.
