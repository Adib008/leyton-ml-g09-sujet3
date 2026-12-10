# Méthode d'annotation : critique, informatif ou bruit

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## 1. En résumé

- Les 301 changements du jeu « or » ont été **pré-annotés** avec une méthode écrite, basée sur la
  recherche, et chaque ligne a une **justification** (la règle utilisée).
- Les **127 changements cibles** (CIR, CII, CICo, JEI) ont été **relus un par un**.
- **Audit (décembre 2026)** : les 60 lignes à l'aveugle ont été annotées une deuxième fois avec la
  grille d'impact des outils professionnels (méthode B). Accord règles / méthode B :
  **kappa = 0,31** (passable) ; 74–78 % d'accord sur les lignes de confiance haute ou moyenne,
  15 % sur les lignes de confiance basse. Détails : `reports/audit_double_annotation.md`.
- Conséquence : la pré-annotation **n'est pas une vérité terrain**. Les 60 lignes de la méthode B
  servent de référence provisoire pour l'évaluation ; les lignes de confiance basse sont à
  ré-annoter avec la grille.

## 2. Définition des trois niveaux

La définition reprend la **règle d'impact** du jeu de données RegTrack (ACL 2026) : si une
entreprise doit changer sa façon d'agir ou de déclarer, c'est une vraie modification ; si elle
peut continuer exactement comme avant, c'est seulement une reformulation.

| Niveau | Question | Exemples (vrais changements du dataset) |
|---|---|---|
| **critique** | L'entreprise doit-elle changer quelque chose (droit, montant, condition, déclaration) ? | JEI : âge maximum porté de 8 à 11 ans (2022) ; seuil de dépenses de recherche porté de 15 % à 20 % (2025) ; exclusion des frais de brevets de l'assiette du CIR (loi de finances 2025) |
| **informatif** | La règle reste la même, mais l'administration la précise ? | Rescrit sur les frais de trajet des chercheurs (2026) ; précisions sur la recherche collaborative (2025) ; exemples de calcul |
| **bruit** | Seule la forme change ? | Renvois réécrits (« cf. BOI-… »), apostrophes, numérotation ; actualités « Commentaires modifiés sans nouveauté doctrinale » ; réorganisations structurelles |

**Pourquoi c'est important pour Leyton :** la doctrine publiée au BOFiP est opposable à
l'administration (article L. 80 A du livre des procédures fiscales). Un changement de doctrine
change donc ce que le client peut invoquer en cas de contrôle.

## 3. Procédure (inspirée de RegTrack et des bonnes pratiques d'annotation assistée)

1. **Pré-annotation par règles** (`src/annotation/preannoter.py`). Chaque ligne reçoit une règle
   de R0 à R13 :
   - signaux dans le **titre de l'actualité** : loi, décret, prorogation, suppression, création,
     taux → changement légal ; précision, rescrit, jurisprudence → précision ; « sans nouveauté
     doctrinale », réorganisation → forme ;
   - signaux dans le **diff** : chiffres avec unité (%, €, ans, dates complètes) modifiés, verbes
     forts (« n'est plus », « à compter du », « abrogé », « prorogé »…), ou au contraire mots
     identiques une fois retirés les renvois et la ponctuation (forme seulement) ;
   - les avis de consultation publique ajoutés ou retirés ne comptent pas comme du fond.
2. **Relecture manuelle** des 127 lignes cibles (colonne `relu = oui`). Elle a ajouté deux règles
   (R0 « sans nouveauté doctrinale », R8b « réorganisation structurelle ») et une correction ligne
   par ligne (ouverture du CIR aux entreprises au régime de taxation au tonnage → critique).
3. **Confiance** : `haute` (147 lignes), `moyenne` (58), `basse` (96) en v1 ; 131 / 109 / 61 en v2. Les lignes `basse` sont
   surtout des versions de 2013–2017 sans actualité liée : elles sont à relire en priorité.
4. **Audit à l'aveugle** (`data/annotation/audit_aveugle.csv`) : 60 lignes (30 cibles,
   30 entraînement) **sans** la pré-annotation. Deux membres les annotent chacun de leur côté.
5. **Mesure** (`src/annotation/mesurer_accord.py`) : kappa de Cohen humain/humain et
   humain/pré-annotation, lu avec l'échelle de Landis et Koch (0,61–0,80 = bon ;
   0,81–1 = presque parfait).

**Pourquoi l'audit est obligatoire :** les études montrent que l'annotation automatique peut être
très bonne (Gilardi et al., 2023), mais que sa qualité dépend fortement de la tâche et du jeu de
données ; elle doit donc toujours être validée contre des étiquettes humaines (Pangakis et al.,
2023). RegTrack fait de même : les pré-étiquettes par règles servent d'échafaudage, les
étiquettes de référence viennent de l'accord entre annotateurs humains.

## 4. Résultat de la pré-annotation (règles v2, après l'audit)

| Groupe | critique | informatif | bruit | Total |
|---|---|---|---|---|
| cible (CIR, CII, CICo, JEI) | 66 | 40 | 21 | 127 |
| entraînement | 65 | 43 | 66 | 174 |
| **Total** | **131** | **83** | **87** | **301** |

Confiance : haute 131, moyenne 109, basse 61. Les corrections v2 (C1 à C4) sont décrites dans
`reports/audit_double_annotation.md`. Elles améliorent l'accord sur les lignes qui ont servi à
les écrire (kappa 0,43 → 0,64) mais pas sur les lignes jamais vues (0,16 → 0,15) : la suite du
projet passe donc par un modèle appris plutôt que par de nouvelles règles.

Version v1 (avant l'audit) : 141 critiques, 101 informatifs, 59 bruit.
Comparé à l'étiquette automatique de départ (`label_auto`) : sur 179 changements « important »,
117 deviennent critiques, 51 informatifs et 11 bruit. La pré-annotation corrige donc le défaut
connu du niveau suggéré, qui mettait presque tout en « critique ».

## 5. Limites connues

- Les règles regardent surtout le début du diff (coupé à 6 000 caractères) et le titre de
  l'actualité : un petit changement de fond au milieu d'une longue réécriture peut être manqué.
- Pour une actualité légale qui touche 25 documents (ex. loi de finances 2025), certains documents
  ne changent que par effet de bord : la règle R10 les met en « informatif », ce qui reste à
  vérifier.
- 61 lignes ont une confiance basse (v2) : c'est la priorité de relecture.

## 6. Ce que l'équipe doit faire

1. Deux membres annotent `audit_aveugle.csv` (environ 1 h chacun), sans ouvrir
   `jeu_or_preannote.csv`.
2. Lancer `python src/annotation/mesurer_accord.py`.
3. Si le kappa humain / pré-annotation est ≥ 0,61 : valider les 61 lignes de confiance basse
   (colonne `niveau_valide`), puis utiliser le jeu pour entraîner le modèle critique / informatif.
   Sinon : corriger les règles avec les désaccords, puis recommencer.

## Sources

- Yu, Li, Ostarek – *RegTrack: A Fine-Grained Benchmark for Multi-Class Legal Change Detection*,
  ACL 2026 SRW : https://aclanthology.org/2026.acl-srw.68.pdf
- Abualhaija et al. – *AI-enabled Regulatory Change Analysis of Legal Requirements* (MURCIA),
  RE 2024 : https://orbilu.uni.lu/bitstream/10993/60766/1/ACSBBZB-RE24.pdf
- Gilardi, Alizadeh, Kubli – *ChatGPT outperforms crowd workers for text-annotation tasks*,
  PNAS 2023 : https://www.pnas.org/doi/10.1073/pnas.2305016120
- Pangakis, Wolken, Fasching – *Automated Annotation with Generative AI Requires Validation*,
  2023 : https://arxiv.org/abs/2306.00176
- Landis, Koch – *The measurement of observer agreement for categorical data*, Biometrics 1977 :
  https://pubmed.ncbi.nlm.nih.gov/843571/
- BOFiP – Garantie contre les changements de doctrine (article L. 80 A du LPF) :
  https://bofip.impots.gouv.fr/bofip/616-PGP.html
- BOFiP – Actualité du 13/08/2025, aménagements du CIR et du CII (loi de finances 2025) :
  https://bofip.impots.gouv.fr/bofip/14709-PGP.html/ACTU-2025-00105
- Leyton – *PLF 2025 : ce qui change pour les dispositifs de financement de l'innovation* :
  https://leyton.com/fr/?p=624
