# Audit de sécurité du dépôt

Groupe 09 – Copilote de veille réglementaire – décembre 2026

Audit fait sur le dépôt complet (commit `c717a27`, 10 décembre 2026), avec les outils
du workflow `.github/workflows/securite.yml`.

## 1. Résultats

| Contrôle | Outil | Résultat |
|---|---|---|
| Secrets et données personnelles dans les fichiers | `verifier_donnees.py` | **0 problème** (après avoir accepté les adresses institutionnelles `gouv.fr` citées par le BOFiP) |
| Failles dans le code Python | bandit (sévérité moyenne et haute) | **0 problème** |
| Vulnérabilités connues des dépendances | pip-audit | **0 vulnérabilité** |
| Intégrité des données | `integrite.py` | Manifeste créé pour **11 fichiers** de données |
| Tests des modules de sécurité | pytest | **31 tests réussis** |
| Faux positifs de la détection d'injection | `garde_llm.py` sur le dataset réel | **0 sur 3 010 textes** |
| Secrets dans l'historique Git | gitleaks | Lancé par GitHub Actions à chaque push |

## 2. Points relevés pendant l'audit

1. **Adresses e-mail dans les données.** Le premier scan a trouvé 109 adresses. Ce sont des boîtes
   de bureaux de la DGFiP citées dans des textes publics de consultation (par exemple
   `bureau.b2-dlf@…gouv.fr`). Ce ne sont pas des données personnelles : le scanner les accepte,
   mais refuse toute autre adresse réelle.
2. **Consultants fictifs.** `data/fictive/consultants.csv` utilise le domaine `.test`, réservé aux
   exemples (RFC 2606) : aucune adresse ne peut être réelle.
3. **Aucune clé d'API** n'est présente. Le futur appel au LLM lira la clé dans `.env`
   (modèle : `.env.exemple`), fichier ignoré par Git.
4. **Collecte.** Les premiers scripts de collecte utilisaient `requests.get` directement, avec un
   timeout mais sans liste blanche ni pause. Le client `client_http.py` doit être utilisé pour
   toute nouvelle collecte.

## 3. Recommandations pour l'équipe

| Priorité | Action | Qui |
|---|---|---|
| Haute | Activer la protection de la branche `main` (Settings → Branches) : pull request obligatoire et workflow « Securite » vert avant la fusion | Propriétaire du dépôt (Adib) |
| Haute | Utiliser `garde_llm.py` pour **tout** appel au LLM (étape 2 et résumé hebdomadaire) | Adib, Aya |
| Haute | Utiliser `echapper_html()` pour tout texte affiché dans le tableau de bord | Aya |
| Moyenne | Enregistrer chaque alerte envoyée avec `journal_alertes.py` | Kenza (routage) |
| Moyenne | Relancer `python src/securite/integrite.py creer` après chaque changement voulu des données, dans le même commit | Tous |
| Basse | Activer « Secret scanning » et « Dependabot alerts » (Settings → Code security) | Propriétaire du dépôt |

## 4. Comment refaire l'audit

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
python src/securite/integrite.py verifier
python src/securite/verifier_donnees.py
bandit -r src -ll
pip-audit -r requirements.txt
```
