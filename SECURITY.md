# Sécurité et protection des données

Groupe 09 – Copilote de veille réglementaire – ESISA × Leyton CognitX

## 1. Quelles données le projet utilise

| Données | Origine | Sensibilité |
|---|---|---|
| Textes du BOFiP (doctrine fiscale, actualités) | Sites publics de l'administration, Licence Ouverte 2.0 | Publiques |
| Consultants (`data/fictive/consultants.csv`) | Créés par l'équipe | **Fictives** (adresses en `.test`) |
| Annotations (critique / informatif / bruit) | Créées par l'équipe | Internes au projet |

Le dépôt ne contient **aucune donnée client de Leyton**, aucune donnée personnelle réelle et
aucun secret. Les seules adresses e-mail réelles présentes sont des adresses institutionnelles
de la DGFiP, citées dans les textes publics du BOFiP.

## 2. Règles pour l'équipe

1. **Jamais de secret dans Git** : les clés d'API (par exemple celle du LLM) vont dans un fichier
   `.env`, qui est ignoré par Git. Le modèle à copier est `.env.exemple`.
2. Si un secret est poussé par erreur : on le **révoque tout de suite** chez le fournisseur.
   Le supprimer du dépôt ne suffit pas, car il reste dans l'historique.
3. Pas de données brutes volumineuses dans le dépôt (`data/raw/`, archives `.tgz`) : elles se
   re-téléchargent avec les scripts de collecte.
4. On travaille sur une branche, puis on fait une pull request : les vérifications automatiques
   tournent avant la fusion dans `main`.

## 3. Collecte responsable des sources

Le module `src/securite/client_http.py` est le client à utiliser pour toute requête vers les
sources officielles. Il applique :

- une **liste blanche** de domaines (BOFiP, data.economie.gouv.fr, Légifrance, impots.gouv.fr) ;
- le **HTTPS obligatoire** ;
- un **User-Agent** qui identifie le projet et un contact ;
- le respect du **robots.txt** de chaque site ;
- une **pause d'au moins 1 seconde** entre deux requêtes vers le même site ;
- un **timeout** et au plus 3 tentatives (en respectant l'en-tête `Retry-After`) ;
- une **taille maximale** de 300 Mo par réponse.

Ces règles sont testées dans `tests/test_securite.py` (sans accès au réseau).

## 4. Autres protections du code

| Module | Protection |
|---|---|
| `src/securite/integrite.py` | Manifeste SHA-256 des données (`data/MANIFEST.sha256`) : toute modification non tracée d'un fichier de données est détectée |
| `src/securite/garde_llm.py` | Garde-fous LLM : nettoyage du texte, détection d'injection de prompt, réponse JSON validée, échappement HTML pour le tableau de bord |
| `src/securite/journal_alertes.py` | Journal des alertes chaîné par empreintes : on prouve quelle alerte a été envoyée, et toute modification après coup est détectée |

L'analyse des menaces (méthode STRIDE et OWASP Top 10 pour les LLM) est dans
`docs/modele_menaces.md`, et les résultats de l'audit du dépôt dans `reports/audit_securite.md`.

## 5. Vérifications automatiques (GitHub Actions)

Le workflow `.github/workflows/securite.yml` tourne à chaque push et à chaque pull request :

| Outil | Ce qu'il vérifie |
|---|---|
| gitleaks | Secrets (clés, jetons) dans **tout l'historique** Git |
| pytest | Les 31 tests des modules de sécurité |
| `integrite.py` | Les données correspondent au manifeste |
| `verifier_donnees.py` | E-mails personnels, téléphones, IBAN, clés d'API et mots de passe dans les fichiers |
| bandit | Failles courantes dans le code Python |
| pip-audit | Vulnérabilités connues dans les dépendances (`requirements.txt`) |

En plus : **CodeQL** (`.github/workflows/codeql.yml`) analyse le code chaque semaine et à chaque
push, et **Dependabot** (`.github/dependabot.yml`) propose les mises à jour de sécurité.

Lancer les mêmes vérifications en local :

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
python src/securite/integrite.py verifier
python src/securite/verifier_donnees.py
bandit -r src -ll
pip-audit -r requirements.txt
```

## 6. Usage d'un LLM (deuxième avis Gemini)

Script : `src/modeles/05_deuxieme_avis_llm.py` (modèle utilisé : `gemini-3.5-flash-lite`, offre gratuite).


- On n'envoie au LLM que des **textes publics** du BOFiP, jamais de données de clients.
- Tout appel passe par `garde_llm.py` : le texte est traité comme une donnée, et seule une
  réponse au format attendu est acceptée.
- La clé d'API est lue depuis `.env`, jamais écrite dans le code.
- Les réponses du LLM sont des **suggestions** : un consultant valide toujours une alerte
  critique avant de l'envoyer à un client. Une alerte que le LLM ne confirme pas passe
  « à revoir » : elle n'est jamais supprimée.
- Offre gratuite : le fournisseur peut utiliser les textes envoyés. C'est acceptable ici
  parce que ce sont des textes publics ; pour des données confidentielles, il faudrait une
  offre payante sans réutilisation des données, ou un modèle local.

## 7. Signaler un problème

Contacter un membre de l'équipe (voir le `README.md`) sans ouvrir d'issue publique.
