# Troisième avis : vote à la majorité

Modèle : openai/gpt-oss-120b (Groq) · textes publics du BOFiP uniquement · règle fixée avant la mesure (voir `06_troisieme_avis_llm.py`).

## Évaluation sur les 60 lignes de référence

Désaccords Prudent / Gemini relus par le troisième modèle : 12.

| Approche                                    |   F1 macro |   Kappa |   Exactitude |   Rappel critique |   Précision critique |   Critiques trouvés (sur 21) |   Fausses alertes |
|:--------------------------------------------|-----------:|--------:|-------------:|------------------:|---------------------:|-----------------------------:|------------------:|
| Prudent seul                                |      0.691 |   0.523 |        0.683 |             0.857 |                0.562 |                           18 |                14 |
| Prudent + Gemini                            |      0.803 |   0.699 |        0.8   |             0.81  |                0.85  |                           17 |                 3 |
| Prudent + Gemini + 3e modèle (vote 2 sur 3) |      0.725 |   0.573 |        0.717 |             0.857 |                0.621 |                           18 |                11 |

## Alertes critiques actuelles

- Alertes « à revoir » relues : 11 ; remises en critique par le vote : 7.
- Injections de prompt détectées : 0.

## Décision

Le vote à 3 retrouve un changement critique de plus mais ramène 8 fausses alertes : il n'est **pas gardé**. La version en service reste Prudent + deuxième avis Gemini.

## Limites

- Réponses reprises depuis la sortie console du lancement du 31/12/2026 : les justifications ne sont pas enregistrées.
- 60 lignes de test : un écart d'un ou deux cas change nettement les chiffres.
- Les étiquettes de référence ont été préparées avec l'aide d'un LLM (Claude) ; une vérification humaine reste nécessaire.
