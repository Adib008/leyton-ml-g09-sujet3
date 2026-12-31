# Fiche du modèle – Copilote de veille réglementaire (IA de confiance)

Groupe 09 – ESISA × Leyton CognitX – décembre 2026.
Format inspiré des « model cards » (Mitchell et al., 2019) et des obligations de transparence
de l'AI Act européen.

## 1. À quoi sert le modèle

| | |
|---|---|
| Tâche | Classer chaque changement d'un texte du BOFiP en **critique**, **informatif** ou **bruit** |
| Utilisateurs | Consultants de Leyton (CIR, CII, CICo, JEI) |
| Décision prise par le modèle | **Aucune.** Il priorise les alertes ; le consultant décide et valide |
| Usage hors périmètre | Conseil fiscal direct à un client, calcul officiel du crédit d'impôt, autres impôts |

## 2. Données

- **Source** : textes publics du BOFiP (doctrine fiscale officielle), 1 505 changements, de 2012 à 2026.
- **Aucune donnée personnelle** : consultants et clients sont fictifs (vérifié à chaque commit par
  `src/securite/verifier_donnees.py`).
- **Étiquettes** : jeu « or » de 301 changements annotés avec une grille d'impact
  (`docs/guide_annotation.md`) ; 60 lignes de référence annotées **à l'aveugle** et jamais
  utilisées pour apprendre.
- **Intégrité** : empreinte SHA-256 de chaque fichier de données (`data/MANIFEST.sha256`),
  contrôlée par la CI.

## 3. Modèle retenu : « Prudent »

Un changement est **critique** si le modèle d'apprentissage **ou** les règles métier le disent.
Choix fixé à l'avance : d'abord au moins 80 % des changements critiques détectés (exigence
métier), ensuite le meilleur F1 macro.

## 4. Performances (référence de 60 lignes, entraînement strict)

| Mesure | Valeur | Lecture simple |
|---|---|---|
| Rappel critique | **0,86** (18 / 21) | Sur 21 vrais changements critiques, 18 sont détectés |
| Précision critique | 0,56 | Environ 1 alerte critique sur 2 est une fausse alerte |
| F1 macro | **0,69** (IC 95 % : 0,57 – 0,80) | Équilibre précision / rappel sur les 3 classes |
| Kappa de Cohen | 0,52 | Accord modéré avec l'annotation humaine |
| Référence : classe majoritaire | F1 0,19 | Ce que donne un modèle naïf |

Détails : `reports/resultats_comparaison_niveaux.md`.

### Deuxième avis d'un modèle de langage (Gemini, offre gratuite)

Une sélection des alertes critiques du modèle Prudent est relue par `gemini-3.5-flash-lite` avec notre
grille (`src/modeles/05_deuxieme_avis_llm.py`). Si le modèle de langage n'est pas d'accord,
l'alerte **n'est pas supprimée** : elle est marquée « à revoir » et passe en priorité basse.

| Approche | F1 macro | Rappel critique | Précision critique | Fausses alertes |
|---|---|---|---|---|
| Prudent seul | 0,69 | 0,86 (18 / 21) | 0,56 | 14 |
| Prudent + deuxième avis | **0,80** | 0,81 (17 / 21) | **0,85** | **3** |

Choix assumé : on divise les fausses alertes par 4 pour un changement critique de moins
(BOI-BIC-CHAMP-80-10-80, 2014), qui reste visible « à revoir ». L'exigence métier
(rappel critique ≥ 0,80) est respectée. Mesuré une seule fois sur la référence, sans réglage.
Sur les 62 changements critiques de la période, 51 sont confirmés et 11 attendent
une relecture. Deux changements déjà évalués dans le lot de référence complètent
les 60 changements du lot « alerte ». Les tests de référence portent sur 60 cas distincts
du comptage par destinataire. Un statut absent ou invalide suspend aussi la notification.

**Troisième avis testé puis écarté.** Nous avons aussi essayé un vote à 3 : un modèle d'une
autre famille (`openai/gpt-oss-120b` via Groq) tranchait les désaccords entre Prudent et
Gemini (`src/modeles/06_troisieme_avis_llm.py`, règle fixée avant la mesure). Il retrouve le
changement critique raté (18 / 21), mais ramène 8 fausses alertes (3 → 11) et le F1 baisse
(0,80 → 0,73). Nous gardons donc deux avis : Prudent + Gemini
(`reports/troisieme_avis_llm.md`).

## 5. Erreurs connues et choix assumé

- **14 fausses alertes** sur 60 (11 changements informatifs et 3 bruits classés critiques) :
  le consultant les écarte en quelques secondes.
- **3 changements critiques ratés** : c'est l'erreur la plus coûteuse (client mal conseillé),
  donc le modèle est réglé pour la limiter, au prix de plus de fausses alertes.
- **Petit jeu de référence** (60 lignes) : l'intervalle de confiance du F1 est large.
- **Étiquettes de référence** produites avec l'aide d'un modèle de langage (Claude) : une
  vérification humaine des 60 lignes rendrait la comparaison avec Gemini plus solide.
- Les règles simples n'étaient d'accord avec la grille que dans 64 % des cas : nous avons
  ré-annoté 193 lignes avant d'entraîner (`reports/reannotation_regles.md`).
- **Apprentissage actif** : 218 changements de plus ont été annotés avec la même grille
  (vérification par l'équipe en cours). Aucun gain fiable en validation croisée : le modèle
  en production ne change pas. Six autres pistes ont été testées sans gain
  (`reports/apprentissage_actif.md`).

## 6. Garanties de confiance

| Garantie | Mise en œuvre |
|---|---|
| Données clients locales | Aucune donnée client envoyée à un service externe ; seul le deuxième avis envoie des **textes publics du BOFiP** à Gemini |
| Explicable | Chaque alerte affiche la raison (règle ou modèle), la probabilité et la source BOFiP |
| Traçable | Journal des alertes chaîné par empreintes SHA-256 (`src/securite/journal_alertes.py`) |
| Validation humaine | Case de relecture avant téléchargement et décision exportable par session. Aucun envoi réel |
| Contrôle des entrées | Garde-fous contre l'injection de prompt (`src/securite/garde_llm.py`) |
| Chiffres vérifiables | Le simulateur cite la règle et la source de chaque montant ; paramètres incertains marqués « à confirmer » |

## 7. AI Act : où se situe le copilote

Le copilote est un **outil d'aide à la décision interne** pour des professionnels : il ne
classe pas des personnes et ne prend aucune décision à leur place. Il ne fait donc pas
partie, à notre avis, des usages « à haut risque » de l'annexe III de l'AI Act. Nous
appliquons quand même les bonnes pratiques de transparence : l'utilisateur sait qu'il lit
une sortie d'IA, les limites sont écrites ici, et une personne valide toujours.
Cette analyse est celle d'étudiants, elle ne remplace pas l'avis d'un juriste.

## 8. Ce qu'il faudrait pour aller plus loin

- Un jeu de référence plus grand, annoté par des consultants de Leyton.
- Les vraies dépenses des clients (déjà connues de Leyton dans les dossiers 2069-A-SD) à la
  place du portefeuille fictif.
- Un suivi des performances dans le temps (dérive des textes et des lois de finances).
