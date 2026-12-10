# Audit de la pré-annotation : double annotation par deux méthodes

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## 1. Le but

La pré-annotation par règles (`src/annotation/preannoter.py`) met chaque changement du jeu « or »
dans un niveau : **critique**, **informatif** ou **bruit**. Avant d'utiliser ces étiquettes pour
entraîner ou évaluer un modèle, il faut savoir **si elles sont fiables**.

Pour cela, les 60 lignes de l'échantillon à l'aveugle (`data/annotation/audit_aveugle.csv`,
30 cibles + 30 entraînement) ont été annotées une **deuxième fois**, par une **autre méthode**
(méthode B), **sans regarder** le résultat des règles.

> **Honnêteté :** la méthode B a été appliquée par l'assistant IA du groupe, pas par un expert
> fiscal de Leyton. C'est donc une **double annotation par deux méthodes indépendantes**, pas une
> validation humaine. Une validation par l'équipe ou par l'encadrant reste recommandée
> (fichiers Excel `audit_annotateur_1.xlsx` / `audit_annotateur_2.xlsx`).

## 2. Méthode B : la grille d'impact des outils professionnels

Les outils de veille réglementaire du marché ne décident pas « critique ou non » avec des mots-clés.
Ils font un **tri** (l'alerte concerne-t-elle l'entreprise ?), puis une **évaluation d'impact** :

- **ServiceNow Regulatory Change Management** (alimenté par Thomson Reuters Regulatory
  Intelligence) : les alertes sont triées, puis des experts métier évaluent l'impact et donnent un
  score ; les écarts sont classés en importance haute, moyenne ou basse selon le risque et l'impact.
- **Wolters Kluwer OneSumX Regulatory Change Management** : les changements sont réduits à ce qui
  compte pour l'entreprise, puis évalués selon leur impact sur l'organisation.
- **Bonne pratique documentaire** (par ex. le Département de l'Énergie des États-Unis) : un
  changement « administratif » est un changement qui **ne modifie ni les obligations ni les
  responsabilités**.

La méthode B applique cette logique **document par document**, en lisant le diff mot à mot (seuls les mots réellement ajoutés ou supprimés) :

| Niveau | Question posée au diff | Exemples |
|---|---|---|
| **critique** | Une règle change-t-elle pour l'entreprise ? création ou suppression d'un dispositif, taux, seuil, plafond, durée, date limite, condition d'accès, champ territorial, obligation déclarative, retrait d'un rescrit | CICo prorogé de 2025 à 2028 ; seuil JEC de 15 % à 20 % ; taux d'intérêt déductible mis à jour ; frais de brevets retirés du CIR |
| **informatif** | La règle est la même, mais elle est précisée ? rescrit, jurisprudence, exemple, définition, référence au nouveau texte européen, document en consultation publique | précision sur le premier recrutement d'un jeune docteur ; petit matériel exclu ; nouveau règlement UE cité |
| **bruit** | Seule la forme change ? renvois, sigles, coquilles, numérotation, page sommaire | « cf. » supprimés ; « TVA » développé ; liens ajoutés au sommaire |

La différence importante avec les règles : la méthode B juge **ce document-là**, pas l'actualité.
Une loi de finances peut toucher 25 documents ; dans beaucoup d'entre eux, seule la citation de la
loi change.

Résultat de la méthode B : 21 critiques, 24 informatifs, 15 bruit
(`data/annotation/audit_methode_b.csv`, avec une justification par ligne).

## 3. Résultats

Commande : `python src/annotation/comparer_methodes.py`

### 3.1 Accord entre les règles (v1) et la méthode B

| Échantillon | Kappa de Cohen | Lecture (Landis & Koch) | Accord brut |
|---|---|---|---|
| 60 lignes | **0,31** | passable | 55 % |

Le seuil fixé dans la méthode (kappa ≥ 0,61) **n'est pas atteint**. Les étiquettes des règles ne
peuvent donc **pas** servir de vérité terrain telles quelles.

### 3.2 La confiance des règles est un bon signal

| Confiance donnée par les règles | Lignes | Accord avec la méthode B |
|---|---|---|
| haute | 31 | **74 %** |
| moyenne | 9 | **78 %** |
| basse | 20 | **15 %** |

Les règles savent quand elles se trompent : presque tous les désaccords viennent des lignes de
confiance basse (versions 2012–2017 sans actualité liée).

### 3.3 Les deux erreurs systématiques

Matrice de confusion (lignes = méthode B, colonnes = règles v1) :

| | critique | informatif | bruit |
|---|---|---|---|
| **critique** | 16 | 4 | 1 |
| **informatif** | 11 | 10 | 3 |
| **bruit** | 2 | 6 | 7 |

1. **Trop de « critique » (11 informatifs → critique).** Quand l'actualité parle d'une loi, la règle
   R9 met « critique » dès qu'une date ou un numéro change dans le diff. Or ce sont souvent les
   **citations de la loi** (« loi n° 2012-1509 du 29 décembre 2012 ») ou d'un règlement européen
   qui changent, pas la règle elle-même.
2. **Renvois pris pour du fond (6 bruit → informatif).** La règle « forme seulement » exige que
   les mots soient exactement les mêmes ; un « cf. » retiré ou un sigle développé suffit à la faire
   échouer.

## 4. Corrections testées (v2) et test honnête

Pour ne pas « tricher », les corrections ont été conçues en regardant **seulement les lignes 1 à
30** (dev). Les lignes 31 à 60 (test) n'ont **pas** été regardées pour corriger les règles.

Corrections ajoutées dans `preannoter.py` (les règles v1 sont gardées dans `preannoter_v1`) :

- **C1** : un pourcentage modifié (hors citation) → critique ;
- **C2** : moins de 25 mots de fond changés (alignement mot à mot, après retrait des citations,
  renvois et sigles) → bruit ;
- **C3** : un rescrit (BOI-RES) → informatif, sauf s'il est retiré ;
- **C4** : actualité légale mais aucun indice de fond une fois les citations retirées → informatif.

| | v1 | v2 |
|---|---|---|
| dev (lignes 1–30) | 0,43 | **0,64** |
| test (lignes 31–60) | 0,16 | **0,15** |
| total | 0,31 | 0,40 |

**Conclusion :** les corrections améliorent les lignes qui ont servi à les écrire, mais **pas** les
lignes jamais vues. Ajouter des règles à la main ne généralise pas : c'est un signe clair qu'il faut
**un modèle appris** (ou un LLM avec la grille d'impact) plutôt que davantage de mots-clés.
Ce résultat négatif est gardé volontairement : il justifie la suite du projet.

Les 24 désaccords restants sont listés dans `reports/desaccords_audit.csv`.

## 5. Décisions pour la suite

1. **Référence d'évaluation** : les 60 lignes de la méthode B deviennent la référence provisoire
   pour **évaluer** les modèles (jamais pour les entraîner).
2. **Étiquettes d'entraînement** : on garde les lignes de confiance **haute et moyenne** des règles
   (environ 75 % d'accord) comme étiquettes faibles ; les lignes de confiance **basse** sont
   ré-annotées avec la grille d'impact avant d'être utilisées.
3. **Validation humaine** : l'équipe (ou l'encadrant) annote les mêmes 60 lignes avec les fichiers
   Excel ; `mesurer_accord.py` calcule alors le kappa humain/méthode B et humain/règles.
4. **Modèle** : comparer règles v2, TF-IDF + régression logistique et un classifieur LLM guidé par
   la grille, sur la référence des 60 lignes.

## 6. Sources

- ServiceNow, documentation *Regulatory Change Management* (tri des alertes, évaluation d'impact
  par des experts, importance haute/moyenne/basse) : https://www.servicenow.com/docs/r/DDKNGuzcS_gt6P_P4KM3Dg/94PW4o4tlDO6Yr1hTLLlFA
- ServiceNow, *Regulatory process flow and tasks* (alertes Thomson Reuters Regulatory Intelligence) : https://www.servicenow.com/docs/r/Z61H6JNUJXKe8NNPQzK7MQ/nxKNXbi_wHbt0Eq9toWXFQ
- Wolters Kluwer, *OneSumX for Regulatory Change Management* : https://www.wolterskluwer.com/en-nz/expert-insights/building-ai-based-expert-solutions-is-a-team-sport-onesumx-proviso
- US Department of Energy, *Administrative Change* : https://www.directives.doe.gov/development-and-review-of-directives/administrative_change
- Landis, J. R. et Koch, G. G. (1977), *The Measurement of Observer Agreement for Categorical Data*, Biometrics.
- Voir aussi `docs/methode_annotation.md` (RegTrack, Gilardi et al. 2023, Pangakis et al. 2023).
