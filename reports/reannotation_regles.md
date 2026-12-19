# Ré-annotation des 193 lignes étiquetées par les règles

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## 1. Pourquoi

Dans le jeu « or » précédent, 193 des 241 lignes d'entraînement gardaient le niveau donné par
les règles (confiance haute ou moyenne). L'audit à l'aveugle estimait leur fiabilité à environ
75 %. Le modèle apprenait donc aussi les erreurs des règles.

Ces 193 lignes ont été relues une par une avec la même grille d'impact que l'audit
(`reports/audit_double_annotation.md`), en lisant les mots réellement ajoutés ou supprimés,
sans afficher le niveau des règles. Chaque ligne a une justification courte
(`data/annotation/reannotation_regles_methode_b.csv`).

## 2. Résultat : les règles se trompaient plus que prévu

Accord règles / grille sur ces 193 lignes : **64 %** (kappa = 0,47), et non 75 % comme estimé.
La confiance « haute » n'est pas plus fiable que la « moyenne » (64 % dans les deux cas).

| Grille ↓ / Règles → | bruit | critique | informatif |
|---|---|---|---|
| **bruit** | 47 | 5 | 2 |
| **critique** | 5 | 43 | 9 |
| **informatif** | 7 | **41** | 34 |

L'erreur principale est la même que dans l'audit : **41 changements informatifs classés
« critique »** par les règles. Exemple typique : une actualité annonce une loi de finances,
mais dans ce document seules les citations, une définition ou un exemple changent.

Les erreurs sont plus fréquentes sur les documents cibles (CIR, CII, CICo, JEI : 47 % de
désaccord) que sur les autres (27 %), car les lois de finances y sont plus nombreuses.

## 3. Nouveau jeu « or »

Les 301 lignes ont maintenant **toutes** un niveau donné par la grille : 94 critiques,
131 informatifs, 76 bruit. Les 60 lignes de référence n'ont pas changé.

## 4. Effet sur les modèles (évaluation stricte sur les 60 lignes de référence)

| Approche | F1 macro avant | F1 macro après | Kappa avant | Kappa après |
|---|---|---|---|---|
| Modèle enrichi | 0,631 | 0,625 | 0,418 | 0,409 |
| Hybride | 0,583 | 0,627 | 0,372 | 0,413 |
| **Prudent (retenu)** | 0,629 | **0,691** | 0,452 | **0,523** |

- L'approche retenue gagne **6 points de F1** et **7 points de kappa**, avec le même rappel
  critique (86 %).
- La validation croisée est maintenant cohérente avec la référence pour les règles (0,60 contre
  0,59). Avant, elle donnait 0,87 : le bruit d'étiquettes la faussait.
- Les fausses alertes (informatif prédit critique) restent le problème principal : c'est
  l'objet de l'étape suivante (variables métier et modèle en deux étages).

## 5. Limite

La grille a été appliquée par l'assistant IA du groupe, pas par un expert fiscal. Une
validation d'un échantillon par l'encadrant reste souhaitable.
