# Copilote de veille réglementaire – Groupe 09

Projet industriel de Machine Learning – ESISA × Leyton CognitX (2026–2027)
Encadrant : Youssef Mekouar

> **Notre copilote ne dit pas seulement qu'un texte a changé. Il dit combien cela coûte à
> chaque client, qui doit agir, et il le prouve.**

| | Lien |
|---|---|
| Page de présentation | https://adib008.github.io/leyton-ml-g09-sujet3/ |
| Application en ligne | https://veille-reglementaire-g09.streamlit.app/ |

## Équipe

| Nom | Prénom | Classe | Partie |
|---|---|---|---|
| Ouyachchi | Adib | A | Machine learning (annotation, jeu « or », modèle Prudent, apprentissage actif, assistant) et moteur du simulateur |
| El Ouaghlidi | Kenza | A | Données BOFiP, routage des alertes, résumés, tableau de bord, portefeuille et vérificateur de risque |
| Benyahia | Aya | A | Sécurité (modèle de menaces, intégrité, journal, garde-fous LLM, deuxième avis LLM, CI), note client, fiche du modèle et page de présentation |

## Le problème

Leyton accompagne les entreprises pour le **CIR**, le **CII**, le **CICo** et le statut **JEI**.
Les règles changent dans le **BOFiP** (doctrine fiscale officielle). Un changement raté peut
faire perdre de l'argent au client ou mener à un redressement lors d'un contrôle fiscal.

## La solution : un agent en 4 étapes

| Étape | Ce que fait l'agent | Résultat |
|---|---|---|
| 1 · Observer | Compare les versions des textes du BOFiP | 1 505 changements suivis (2012–2026) |
| 2 · Comprendre | Classe chaque changement : critique, informatif ou bruit, puis un deuxième avis d'un LLM (Gemini) relit les alertes critiques du lot sélectionné | F1 macro 0,80 avec le deuxième avis (0,69 sans) ; fausses alertes divisées par 4 ; 81 % des critiques détectés |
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

# deuxième avis LLM (clé gratuite Google AI Studio dans .env : LLM_API_KEY=...)
python src/modeles/05_deuxieme_avis_llm.py              # relit les alertes (textes publics uniquement)
python src/modeles/05_deuxieme_avis_llm.py --evaluer    # mesure sur les 60 lignes de référence

pip install -r requirements-dev.txt && python -m pytest -q tests
```

## Sécurité et relecture

Dans l’onglet **Sécurité**, utilise les filtres pour examiner les désaccords. Les
décisions du consultant restent dans la session et sont exportables en CSV. La
démonstration ne contacte aucun modèle et n’envoie aucun message. Pour une note,
sélectionne le client et la réforme puis confirme la relecture avant de télécharger.

Le traitement par lots fonctionne aussi hors ligne avec les avis enregistrés.

```bash
python src/routage/router_alertes.py
python src/routage/resume_hebdomadaire.py
python src/securite/integrite.py verifier
python src/securite/verifier_donnees.py --strict
```

Les candidats du deuxième avis proviennent directement des prédictions. Après
une actualisation des avis, relancer le routage et les résumés. Un changement
critique sans confirmation reste dans la file de relecture. Le journal actif
est `reports/journal_decisions.jsonl`. L’ancien journal est conservé comme archive.
Le contrôle de cohérence porte sur les douze mois du lot par défaut.

[Consulter les contrôles automatisés](https://github.com/Adib008/leyton-ml-g09-sujet3/actions/workflows/securite.yml)
· [Lire le bilan de sécurité](reports/audit_securite.md)

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| `data/` | Changements BOFiP, jeu « or » annoté, règles CIR/CII (`regles/`), données fictives, manifeste SHA-256 |
| `src/annotation/` | Pré-annotation, mesure de l'accord, construction du jeu « or » |
| `src/modeles/` | Comparaison des 6 approches, prédictions, apprentissage actif, deuxième avis LLM |
| `src/routage/` | Routage des alertes vers les consultants et résumés hebdomadaires |
| `src/assistant/` | Assistant de questions de la vue agent |
| `src/simulateur/` | Moteur CIR/CII, portefeuille, lien veille → euros, vérificateur de risque, note client |
| `src/securite/` | Collecte sécurisée, intégrité, journal chaîné, garde-fous LLM, contrôle des données |
| `app/` | Tableau de bord Streamlit |
| `reports/` | Résultats, rapports d'impact, notes clients |
| `docs/` | Guide d'annotation, simulateur, modèle de menaces, fiche du modèle, page de présentation (`index.html`) |

## Confiance et limites

- Données publiques (BOFiP) et clients **fictifs** uniquement. Le script Gemini et l’expérience
  facultative Groq utilisent uniquement des textes publics du BOFiP.
- Chaque montant cite sa règle et sa source ; les paramètres incertains sont marqués « à confirmer ».
- Les estimations sont **indicatives** : la déclaration n° 2069-A-SD et l'avis du consultant font foi.
- Le téléchargement de la note suppose une relecture. Les notifications sont simulées.
- Les étiquettes de référence ont été préparées avec l'aide d'un LLM ; leur vérification par l'équipe est en cours.
- Détails : [`docs/fiche_modele.md`](docs/fiche_modele.md), [`docs/modele_menaces.md`](docs/modele_menaces.md),
  [`docs/simulateur.md`](docs/simulateur.md), [`SECURITY.md`](SECURITY.md).
