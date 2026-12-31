"""
Deuxième avis d'un LLM (Gemini, API gratuite) sur les changements critiques.

Idée : le modèle « Prudent » détecte 86 % des changements critiques, mais environ une
alerte critique sur deux est fausse. Un LLM relit seulement les textes concernés, avec
notre grille, et dit s'il s'agit d'une vraie règle changée ou d'une simple réécriture.

Textes envoyés : UNIQUEMENT des textes publics du BOFiP (jamais de données clients).
  - les 60 lignes de référence (pour mesurer honnêtement l'apport du LLM) ;
  - les alertes critiques actuelles (prédictions des 12 derniers mois).
Sécurité (src/securite/garde_llm.py) : texte nettoyé, injections signalées, réponse JSON
validée. La clé est lue dans le fichier .env (jamais dans Git).

Étapes :
    1. sur un PC avec internet :  python src/modeles/05_deuxieme_avis_llm.py
       -> reports/deuxieme_avis_llm.csv  (reprend où il s'est arrêté si on le relance)
    2. partout (sans internet) :  python src/modeles/05_deuxieme_avis_llm.py --evaluer
       -> reports/deuxieme_avis_llm.md
"""
import argparse
import csv
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from src.routage.router_alertes import charger_predictions  # noqa: E402
from src.securite import garde_llm  # noqa: E402

FICHIER_SORTIE = RACINE / "reports" / "deuxieme_avis_llm.csv"
RAPPORT = RACINE / "reports" / "deuxieme_avis_llm.md"
URL_API = "https://generativelanguage.googleapis.com/v1beta"
MODELE_PAR_DEFAUT = "gemini-2.5-flash"
PAUSE_SECONDES = 6            # moins de 10 requêtes par minute (limites de l'offre gratuite)
COLONNES = ["change_id", "lot", "niveau_llm", "justification_llm", "injection_detectee",
            "modele", "date_appel"]

# Précisions de notre grille d'impact (méthode B), ajoutées à la consigne d'Aya
GRILLE = (
    "Règles de notre grille :\n"
    "- critique seulement si CE texte contient le changement de fond (taux, seuil, plafond, "
    "date d'application, condition, obligation déclarative, création, suppression, "
    "prorogation, retrait des commentaires ou d'un rescrit) ;\n"
    "- une même loi modifie souvent plusieurs textes : si celui-ci est seulement réécrit, "
    "réorganisé ou mis en cohérence, c'est informatif ;\n"
    "- informatif : précision, exemple ajouté, jurisprudence, rescrit, consultation publique, "
    "nouveau texte européen cité ;\n"
    "- bruit : orthographe, sigles, renvois, numérotation, citations, page sommaire ;\n"
    "- en cas de doute entre critique et informatif, choisir critique.\n"
)

spec = importlib.util.spec_from_file_location("comparaison",
                                              Path(__file__).parent / "02_comparaison_niveaux.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)


# ---------------------------------------------------------------- configuration
def lire_env(chemin=RACINE / ".env"):
    """Lit un fichier .env simple (CLE=valeur) sans bibliothèque en plus."""
    valeurs = {}
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                valeurs[cle.strip()] = valeur.strip().strip('"').strip("'")
    return valeurs


def changements_a_verifier():
    """Les 60 lignes de référence + les alertes critiques actuelles, sans doublon."""
    donnees = cmp.charger_donnees()
    reference = donnees[donnees["usage"] == "reference"][["change_id"]].assign(lot="reference")
    predictions, _ = charger_predictions()
    alertes = predictions.loc[predictions["niveau_predit"] == "critique",
                              ["change_id"]].drop_duplicates()
    alertes = alertes[~alertes["change_id"].isin(reference["change_id"])].assign(lot="alerte")
    liste = pd.concat([reference, alertes], ignore_index=True)
    textes = pd.read_parquet(cmp.FICHIER_CHANGEMENTS)[["change_id", "doc_id", "titre",
                                                      "actu_titre", "diff"]]
    return liste.merge(textes, on="change_id", how="left").fillna("")


def texte_du_changement(ligne):
    return (f"Document : {ligne['doc_id']} – {ligne['titre']}\n"
            f"Actualité BOFiP liée : {ligne['actu_titre'] or 'aucune'}\n"
            f"Lignes supprimées (-) et ajoutées (+) :\n{ligne['diff']}")


# ---------------------------------------------------------------- appel à Gemini
REFLEXION = {"thinkingLevel": "low"}   # réponse courte : pas besoin d'une longue réflexion


def appeler_gemini(prompt, cle, modele):
    global REFLEXION
    config = {
        "temperature": 0,
        "responseMimeType": "application/json",
        "responseSchema": {
            "type": "OBJECT",
            "properties": {"niveau": {"type": "STRING",
                                      "enum": ["critique", "informatif", "bruit"]},
                           "justification": {"type": "STRING"}},
            "required": ["niveau", "justification"],
        },
    }
    for tentative in range(5):
        if REFLEXION:
            config["thinkingConfig"] = REFLEXION
        else:
            config.pop("thinkingConfig", None)
        corps = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                 "generationConfig": config}
        debut = time.time()
        try:
            reponse = requests.post(f"{URL_API}/models/{modele}:generateContent",
                                    headers={"x-goog-api-key": cle}, json=corps,
                                    timeout=(15, 180), allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            print(f"   pas de réponse (essai {tentative + 1}/5), nouvel essai dans 20 s")
            time.sleep(20)
            continue
        if reponse.status_code == 400 and REFLEXION and "thinking" in reponse.text.lower():
            REFLEXION = None          # ce modèle n'accepte pas ce réglage : on l'enlève
            continue
        if reponse.status_code in (429, 500, 503):
            print(f"   serveur occupé ({reponse.status_code}), nouvel essai dans {20 * (tentative + 1)} s")
            time.sleep(20 * (tentative + 1))
            continue
        if reponse.status_code == 404:
            raise SystemExit(f"Modèle « {modele} » introuvable. Modèles disponibles :\n"
                             + "\n".join(modeles_disponibles(cle)))
        if reponse.status_code >= 300:
            raise SystemExit(f"Erreur du fournisseur ({reponse.status_code})")
        print(f"   réponse en {time.time() - debut:.0f} s")
        try:
            morceaux = reponse.json()["candidates"][0]["content"]["parts"]
            return "".join(m.get("text", "") for m in morceaux if not m.get("thought"))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as erreur:
            raise garde_llm.ReponseInvalide("réponse Gemini incomplète") from erreur
    raise SystemExit("Pas de réponse après 5 essais. Relancez plus tard : le script reprendra "
                     "là où il s'est arrêté.")


def modeles_disponibles(cle):
    reponse = requests.get(f"{URL_API}/models", headers={"x-goog-api-key": cle}, timeout=30)
    reponse.raise_for_status()
    return [m["name"].split("/")[-1] for m in reponse.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def lancer():
    env = {**lire_env(), **os.environ}
    cle = env.get("LLM_API_KEY", "")
    if not cle:
        raise SystemExit("Clé absente : ajoutez LLM_API_KEY=... dans le fichier .env")
    modele = env.get("LLM_MODELE", MODELE_PAR_DEFAUT)
    deja = set()
    if FICHIER_SORTIE.exists():
        deja = set(pd.read_csv(FICHIER_SORTIE, dtype=str)["change_id"])
    a_faire = changements_a_verifier()
    a_faire = a_faire[~a_faire["change_id"].isin(deja)]
    print(f"{len(deja)} déjà faits, {len(a_faire)} à examiner pour le modèle {modele}")
    nouveau = not FICHIER_SORTIE.exists()
    with open(FICHIER_SORTIE, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        if nouveau:
            ecrivain.writeheader()
        for n, ligne in enumerate(a_faire.to_dict("records"), start=1):
            resultat = garde_llm.examiner(
                texte_du_changement(ligne), GRILLE,
                lambda prompt: appeler_gemini(prompt, cle, modele))
            ecrivain.writerow({"change_id": ligne["change_id"], "lot": ligne["lot"],
                               "niveau_llm": resultat["niveau"],
                               "justification_llm": resultat["justification"],
                               "injection_detectee": resultat["injection_detectee"],
                               "modele": modele,
                               "date_appel": "" if resultat["injection_detectee"] else
                               datetime.now(timezone.utc).isoformat(timespec="seconds")})
            f.flush()
            print(f"{n}/{len(a_faire)} {ligne['change_id']} -> {resultat['niveau'] or 'refusé'}")
            if not resultat["injection_detectee"]:
                time.sleep(PAUSE_SECONDES)
    print(f"Terminé : {FICHIER_SORTIE.name}")


# ---------------------------------------------------------------- évaluation (hors ligne)
def evaluer():
    avis = pd.read_csv(FICHIER_SORTIE, dtype=str, keep_default_na=False)
    donnees = cmp.charger_donnees()
    reference = donnees[donnees["usage"] == "reference"].reset_index(drop=True)
    strict = donnees[(donnees["usage"] == "entrainement")
                     & ~donnees["doc_id"].isin(set(reference["doc_id"]))].reset_index(drop=True)
    prudent = cmp.APPROCHES["6. Prudent (critique si modèle OU règles)"]().entrainer(strict)
    reference["prudent"] = prudent.predire(reference)
    reference = reference.merge(avis[["change_id", "niveau_llm"]], on="change_id", how="left")
    manquants = int((reference["niveau_llm"].fillna("") == "").sum())
    llm = reference["niveau_llm"].replace("", None).fillna(reference["prudent"])

    # Combinaison : le LLM ne peut que retirer une alerte critique du modèle Prudent
    filtre = reference["prudent"].where(~((reference["prudent"] == "critique")
                                          & (llm != "critique")), llm)
    lignes = []
    for nom, pred in [("Prudent seul (modèle actuel)", reference["prudent"]),
                      ("LLM seul", llm), ("Prudent + deuxième avis du LLM", filtre)]:
        m = cmp.mesurer(reference["niveau_final"], pred)
        lignes.append({"Approche": nom, **{k: round(v, 3) for k, v in m.items()}})
    tableau = pd.DataFrame(lignes)

    alertes = avis[avis["lot"] == "alerte"]
    confirmees = int((alertes["niveau_llm"] == "critique").sum())
    texte = ["# Deuxième avis d'un LLM sur les changements critiques", "",
             f"Modèle : {', '.join(sorted(set(avis['modele'])))} · textes publics du BOFiP "
             "uniquement · consigne et garde-fous : `src/securite/garde_llm.py` et "
             "`src/modeles/05_deuxieme_avis_llm.py`.", "",
             "## Évaluation sur les 60 lignes de référence", "",
             f"Réponses manquantes ou refusées : {manquants} (remplacées par le modèle Prudent).", "",
             tableau.to_markdown(index=False), "",
             "« Prudent + deuxième avis » : une alerte critique du modèle n'est gardée que si le "
             "LLM la confirme ; le LLM ne crée jamais d'alerte.", "",
             "## Lot complémentaire hors référence", "",
             f"- Alertes relues : {len(alertes)} ; confirmées critiques par le LLM : {confirmees} ; "
             f"requalifiées : {len(alertes) - confirmees}.",
             f"- Injections de prompt détectées : "
             f"{int((avis['injection_detectee'] != '').sum())}.", "",
             "## Décision", "",
             "Les alertes en désaccord, sans avis ou avec réponse refusée attendent une "
             "relecture humaine. Seule une confirmation donne une notification simulée.", "",
             "## Limites", "",
             f"- Justifications non enregistrées : {int((avis['justification_llm'] == '').sum())} "
             "sur les deux lots. Les avis historiques restent identifiés.",
             "- Les étiquettes de référence ont été produites avec l'aide d'un autre LLM (Claude) ; "
             "une vérification humaine des 60 lignes rend la comparaison plus juste.",
             "- Offre gratuite : les textes envoyés peuvent être utilisés par le fournisseur. "
             "C'est acceptable ici car ce sont des textes publics ; jamais de données clients.", ""]
    RAPPORT.write_text("\n".join(texte), encoding="utf-8")
    print(tableau.to_string(index=False))


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parseur.add_argument("--evaluer", action="store_true", help="évaluer sans appeler l'API")
    if parseur.parse_args().evaluer:
        evaluer()
    else:
        lancer()
