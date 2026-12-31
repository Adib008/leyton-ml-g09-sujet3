# Audit de sécurité du dépôt

Groupe 09 – Copilote de veille réglementaire – décembre 2026

## Contrôles du 31 décembre 2026

Sur la version revue avec Python 3.11, 148 tests passent. Le manifeste correspond
à 15 fichiers sous Windows. Le contrôle des fichiers en mode strict et Bandit sur
`src` et `app` terminent sans signalement au seuil configuré. Le journal de décisions
contient 68 notifications simulées et 11 dossiers en relecture. Un second passage
sur le même lot ne génère aucune notification supplémentaire.

**Dépendance à suivre.** L’audit local de `requirements.txt` signale
[Pillow 13.0.0, CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9).
Streamlit installe cette bibliothèque. Le projet ne fait pas d’appel direct à ImageMath.
Le correctif annoncé en 13.1.0 était indisponible sur l’index lors de la vérification.
Conserver l’audit bloquant. Dès la publication du correctif, reconstruire l’environnement,
vérifier la version effectivement installée et relancer les tests ainsi que
`pip-audit -r requirements.txt`. Le résultat du contrôle en cours est visible dans
[GitHub Actions](https://github.com/Adib008/leyton-ml-g09-sujet3/actions/workflows/securite.yml).

---

## Archive du 10 décembre 2026

Les observations et recommandations ci-dessous concernent exclusivement la version initiale.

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
