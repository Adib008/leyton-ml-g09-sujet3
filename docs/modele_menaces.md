# Modèle de menaces du copilote de veille réglementaire

Groupe 09 – ESISA × Leyton CognitX – décembre 2026

## 1. Le système à protéger

```
 Sources officielles        Collecte          Données          Modèle / LLM        Sorties
 (BOFiP, Légifrance)  -->  client_http  -->  data/*.csv  -->  classification  -->  alertes, résumé,
                           (HTTPS, robots)   (manifeste)      (garde_llm)          tableau de bord
                                                                                   (journal_alertes)
```

**Ce qui a de la valeur :**
- la **justesse des alertes** : une alerte critique ratée ou fausse peut changer le conseil donné à
  un client de Leyton (CIR, CII, JEI) ;
- les **données annotées** (le jeu « or ») qui servent à entraîner et évaluer le modèle ;
- les **secrets** (clé de l'API du LLM) ;
- la **traçabilité** : savoir quelle alerte a été envoyée, à qui et quand.

## 2. Analyse STRIDE

STRIDE est une méthode de Microsoft qui classe les menaces en 6 familles.

| Famille | Menace concrète dans le projet | Protection mise en place | Où |
|---|---|---|---|
| **S**poofing (usurpation) | Un faux site se fait passer pour le BOFiP (DNS, Wi-Fi public) | HTTPS obligatoire + liste blanche de domaines | `client_http.py` |
| **T**ampering (falsification) | Un fichier d'annotations est modifié : le modèle apprend ou est évalué sur de fausses étiquettes | Manifeste SHA-256 vérifié à chaque push | `integrite.py`, CI |
| **T**ampering | Une instruction cachée dans un texte pousse le LLM à classer une alerte critique en « bruit » (injection de prompt) | Nettoyage, blocage avant appel sur signal, balises, réponse JSON contrôlée | `garde_llm.py` |
| **R**epudiation (contestation) | Perte de la trace d’une décision de routage simulée | Journal des décisions chaîné et rapprochement avec le lot attendu | `journal_alertes.py` |
| **I**nformation disclosure (fuite) | Clé d'API ou donnée personnelle poussée sur GitHub (dépôt public) | `.gitignore`, `.env`, gitleaks, scan des fichiers | `.gitignore`, `verifier_donnees.py`, CI |
| **D**enial of service (déni de service) | La collecte surcharge le site du BOFiP et l'équipe est bloquée ; un fichier énorme remplit le disque | Pause de 1 s, robots.txt, 3 tentatives max, taille max de 300 Mo | `client_http.py` |
| **E**levation of privilege | Une dépendance vulnérable permet d'exécuter du code ; une réponse du LLM contient du HTML/JS affiché dans le tableau de bord (XSS) | pip-audit, Dependabot, CodeQL, bandit ; échappement HTML | CI, `garde_llm.echapper_html` |

## 3. Risques propres aux LLM (OWASP Top 10 pour les applications LLM)

| Risque OWASP | Application au projet | Protection |
|---|---|---|
| LLM01 Injection de prompt | Texte BOFiP falsifié ou piégé envoyé au LLM | Texte présenté comme une **donnée** entre balises, détection de phrases d'injection, caractères invisibles retirés |
| LLM02 Fuite d'informations sensibles | Envoyer des données de clients au LLM | Seuls des textes **publics** sont envoyés (règle écrite dans `SECURITY.md`) |
| LLM05 Mauvaise gestion des sorties | Utiliser la réponse brute du LLM | Seul un JSON `{"niveau", "justification"}` avec un niveau connu est accepté |
| LLM09 Désinformation | Le LLM se trompe avec assurance | Un consultant valide toute alerte critique ; évaluation sur les 60 lignes de référence |

Test sur les vraies données : la détection d'injection a été lancée sur les **1 505 diffs** et les
**1 505 textes d'actualité** du dataset : **0 signalement sur ces exemples**.

## 4. Risques acceptés (hors du périmètre du projet étudiant)

- Pas d'authentification sur le tableau de bord : la démo Streamlit est publique, avec des données publiques
  et des consultants fictifs. En production, il faudrait une connexion (SSO de Leyton).
- La détection d'injection par mots-clés peut être contournée par une attaque bien écrite :
  c'est pour cela que la validation de la sortie et la relecture humaine restent obligatoires.
- Le manifeste protège contre une modification accidentelle ou non tracée, pas contre une
  personne qui modifie à la fois les données et le manifeste : la revue des pull requests
  couvre ce cas.


## 5. Périmètre de la démo publique

Les avis déjà calculés sont lus depuis le dépôt. Les exemples interactifs fonctionnent
en mémoire. La relecture et la case de vérification de la note ne constituent ni une
signature ni une authentification. Les choix ne persistent pas après la session,
sauf si la personne exporte ses décisions. Les entrées du journal concernent le
routage simulé, sans preuve de remise d’un message. Le contrôle vérifie la chaîne
et la dernière décision attendue pour chaque destinataire du lot courant.
Une référence externe de confiance serait nécessaire pour attester tout l’historique.
