# Guide d'annotation – Copilote de veille réglementaire (G09)

Ce guide sert à remplir `data/annotation/jeu_or_a_annoter.csv`.
Deux membres annotent les **mêmes lignes**, **chacun de son côté**, sans regarder les réponses de l'autre.

## 1. Ce que vous lisez pour chaque ligne

- `titre` : le document BOFiP concerné.
- `date_old` → `date_new` : les deux versions comparées.
- `actu_titre` : l'actualité publiée avec la nouvelle version (vide si aucune).
- `diff` : les lignes supprimées (`- `) et ajoutées (`+ `).
- `niveau_suggere` : une proposition automatique. **Ne la recopiez pas sans vérifier.**
- `source_url` : le lien pour lire le document en entier si besoin.

## 2. Colonne `niveau` : une seule valeur parmi 3

| Valeur | Question à se poser | Exemples |
|---|---|---|
| `critique` | Est-ce que **la règle change** pour l'entreprise ? | Un taux, un plafond, un seuil, une date ou une condition change. Un dispositif est créé, prorogé ou supprimé. Une dépense n'est plus acceptée. |
| `informatif` | La règle est la même, mais **l'administration précise** comment l'appliquer ? | Rescrit, nouvel exemple de calcul, jurisprudence citée, précision sur une définition. |
| `bruit` | Seule **la forme** change ? | Orthographe, ponctuation, liens, numérotation, mise en page, mise à jour d'un renvoi sans effet. |

**Règles pour trancher :**

1. Si un chiffre change (%, €, nombre d'années, date d'effet) → `critique`.
2. Si une phrase avec « n'est plus », « ne peuvent plus », « à compter du », « abrogé », « prorogé » apparaît → probablement `critique`. Vérifiez le sens.
3. Si vous hésitez entre `critique` et `informatif` → choisissez `critique` et écrivez pourquoi dans `commentaire`.
4. Si le diff est vide ou ne montre que des espaces ou des liens → `bruit`.
5. Si vous ne comprenez pas le changement → laissez vide et écrivez `?` dans `commentaire`.

## 3. Colonne `dispositifs` : zéro, un ou plusieurs

Valeurs possibles, séparées par `;` : `CIR`, `CII`, `CICo`, `JEI`.
Laissez vide si le changement ne concerne aucun des quatre.

| Dispositif | Indices dans le texte |
|---|---|
| CIR | « crédit d'impôt recherche », article 244 quater B, BOI-BIC-RICI-10-10 |
| CII | « dépenses d'innovation », « crédit d'impôt innovation », BOI-BIC-RICI-10-10-45 |
| CICo | « recherche collaborative », article 244 quater B bis, BOI-BIC-RICI-10-15 |
| JEI | « jeune entreprise innovante », JEU, JEC, JEII, article 44 sexies-0 A |

## 4. Organisation

1. L'annotateur 1 remplit `niveau_annotateur_1` et `dispositifs_annotateur_1`.
2. L'annotateur 2 remplit `niveau_annotateur_2` et `dispositifs_annotateur_2`.
3. On mesure l'accord :
   `python src/collecte/04_echantillon_annotation.py accord`
4. On discute les désaccords ensemble et on remplit `niveau_final` et `dispositifs_final`.
5. Objectif : un kappa de Cohen d'au moins 0,6. En dessous, on améliore ce guide et on refait 30 lignes.

**Rythme conseillé :** 50 lignes par séance, pas plus (la fatigue fait baisser la qualité).

## 5. Exemples réels pour s'entraîner

Voir `data/seed/exemples_reels.csv` : 8 actualités BOFiP réelles, déjà classées avec la raison.
