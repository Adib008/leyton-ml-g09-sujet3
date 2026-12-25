# Copilote de veille réglementaire – Groupe 09

Projet industriel de Machine Learning – ESISA × Leyton CognitX (2026–2027)
Encadrant : Youssef Mekouar

> **Notre copilote ne dit pas seulement qu'un texte a changé. Il dit combien cela coûte à
> chaque client, qui doit agir, et il le prouve.**

## Équipe

| Nom | Prénom | Classe | Partie |
|---|---|---|---|
| Ouyachchi | Adib | A | Machine learning (annotation, jeu « or », modèle Prudent) et moteur du simulateur |
| El Ouaghlidi | Kenza | A | Données BOFiP, routage des alertes, résumés, tableau de bord, portefeuille et vérificateur de risque |
| Benyahia | Aya | A | Sécurité (modèle de menaces, intégrité, journal, garde-fous LLM, CI), note client et fiche du modèle |

## Le problème

Leyton accompagne les entreprises pour le **CIR**, le **CII**, le **CICo** et le statut **JEI**.
Les règles changent dans le **BOFiP** (doctrine fiscale officielle). Un changement raté peut
faire perdre de l'argent au client ou mener à un redressement lors d'un contrôle fiscal.

## La solution : un agent en 4 étapes

| Étape | Ce que fait l'agent | Résultat |
|---|---|---|
| 1 · Observer | Compare les versions des textes du BOFiP | 1 505 changements suivis (2012–2026) |
| 2 · Comprendre | Classe chaque changement : critique, informatif ou bruit | 86 % des critiques détectés, F1 macro 0,69 |
| 3 · Calculer | Chiffre l'impact en euros, client par client, avec des règles datées et sourcées | Loi de finances 2025 : −4,4 M€ sur 25 clients fictifs |
| 4 · Agir | Prévient le bon consultant, signale le risque de contrôle, prépare la note client | 10 déclarations 2025 à risque élevé, 1,17 M€ déclarés en trop |

## Lancer le projet

```bash
pip install -r requirements.txt
streamlit run app/tableau_de_bord.py          # tableau de bord (6 onglets, dont la vue agent)

python -m src.simulateur.portefeuille         # impact des lois de finances sur le portefeuille
python -m src.simulateur.lien_veille          # alertes critiques avec leur impact en euros
python -m src.simulateur.verificateur_risque  # risque de contrôle fiscal
python -m src.simulateur.note_client          # notes d'impact des clients les plus touchés

pip install -r requirements-dev.txt && python -m pytest -q tests   # 100 tests
```

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| `data/` | Changements BOFiP, jeu « or » annoté, règles CIR/CII (`regles/`), données fictives, manifeste SHA-256 |
| `src/annotation/` | Pré-annotation, mesure de l'accord, construction du jeu « or » |
| `src/modeles/` | Comparaison des 6 approches et prédictions |
| `src/routage/` | Routage des alertes vers les consultants et résumés hebdomadaires |
| `src/simulateur/` | Moteur CIR/CII, portefeuille, lien veille → euros, vérificateur de risque, note client |
| `src/securite/` | Collecte sécurisée, intégrité, journal infalsifiable, garde-fous LLM, contrôle des données |
| `app/` | Tableau de bord Streamlit |
| `reports/` | Résultats, rapports d'impact, notes clients |
| `docs/` | Guide d'annotation, simulateur, modèle de menaces, fiche du modèle |

## Confiance et limites

- Données publiques (BOFiP) et clients **fictifs** uniquement ; tout fonctionne **en local**.
- Chaque montant cite sa règle et sa source ; les paramètres incertains sont marqués « à confirmer ».
- Les estimations sont **indicatives** : la déclaration n° 2069-A-SD et l'avis du consultant font foi.
- Aucune note n'est envoyée sans validation humaine.
- Détails : [`docs/fiche_modele.md`](docs/fiche_modele.md), [`docs/modele_menaces.md`](docs/modele_menaces.md),
  [`docs/simulateur.md`](docs/simulateur.md), [`SECURITY.md`](SECURITY.md).
