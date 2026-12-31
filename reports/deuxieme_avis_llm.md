# Deuxième avis d'un LLM sur les changements critiques

Modèle : gemini-3.5-flash-lite · textes publics du BOFiP uniquement · consigne et garde-fous : `src/securite/garde_llm.py` et `src/modeles/05_deuxieme_avis_llm.py`.

## Évaluation sur les 60 lignes de référence

Réponses manquantes ou refusées : 0 (remplacées par le modèle Prudent).

| Approche                       |   F1 macro |   Kappa |   Exactitude |   Rappel critique |   Précision critique |
|:-------------------------------|-----------:|--------:|-------------:|------------------:|---------------------:|
| Prudent seul (modèle actuel)   |      0.691 |   0.523 |        0.683 |             0.857 |                0.562 |
| LLM seul                       |      0.646 |   0.466 |        0.65  |             0.857 |                0.72  |
| Prudent + deuxième avis du LLM |      0.803 |   0.699 |        0.8   |             0.81  |                0.85  |

« Prudent + deuxième avis » : une alerte critique du modèle n'est gardée que si le LLM la confirme ; le LLM ne crée jamais d'alerte.

## Lot complémentaire hors référence

- Alertes relues : 60 ; confirmées critiques par le LLM : 49 ; requalifiées : 11.
- Injections de prompt détectées : 0.

Le lot de routage regroupe 62 changements critiques, dont deux déjà présents
dans la référence. Avec ces deux confirmations, 51 changements sont confirmés
et 11 passent en relecture. Les 79 décisions comptent chaque destinataire.

## Décision

Option retenue par l'équipe : une alerte critique que le LLM ne confirme pas reste visible avec le statut « à revoir » (priorité basse) ; elle n'est jamais supprimée. Changement critique raté en plus : BOI-BIC-CHAMP-80-10-80 (2014-06-27).

## Limites

- Réponses reprises depuis la sortie console du premier lancement (25/12/2026) : les justifications du LLM ne sont pas enregistrées pour ce lancement.
- Les étiquettes de référence ont été produites avec l'aide d'un autre LLM (Claude) ; une vérification humaine des 60 lignes rend la comparaison plus juste.
- Offre gratuite : les textes envoyés peuvent être utilisés par le fournisseur. C'est acceptable ici car ce sont des textes publics ; jamais de données clients.
