"""
Troisième avis : un modèle de langage d'une autre famille (via Groq, offre gratuite) tranche
les désaccords entre le modèle « Prudent » et Gemini.

Règle fixée AVANT toute mesure (vote à la majorité, 2 sur 3) :
  - le troisième modèle relit seulement les alertes que Prudent classe « critique » et que
    Gemini ne confirme pas ;
  - s'il dit « critique », l'alerte reste critique (Prudent + troisième modèle = 2 voix) ;
  - sinon elle passe « à revoir » comme avant (Gemini + troisième modèle = 2 voix) ;
  - aucun modèle de langage ne crée d'alerte, et aucune alerte n'est supprimée.

Textes envoyés : UNIQUEMENT des textes publics du BOFiP. Clé lue dans .env (GROQ_API_KEY).

Étapes :
    1. python src/modeles/06_troisieme_avis_llm.py            -> reports/troisieme_avis_llm.csv
    2. python src/modeles/06_troisieme_avis_llm.py --evaluer  -> reports/troisieme_avis_llm.md
"""
import argparse
import csv
import importlib.util
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from src.securite import garde_llm  # noqa: E402

ICI = Path(__file__).parent
spec = importlib.util.spec_from_file_location("avis2", ICI / "05_deuxieme_avis_llm.py")
avis2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(avis2)
cmp = avis2.cmp

FICHIER_AVIS2 = RACINE / "reports" / "deuxieme_avis_llm.csv"
FICHIER_SORTIE = RACINE / "reports" / "troisieme_avis_llm.csv"
RAPPORT = RACINE / "reports" / "troisieme_avis_llm.md"
URL_API = "https://api.groq.com/openai/v1"
# Premier modèle disponible dans cet ordre (une autre famille que Gemini)
PREFERES = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b",
            "meta-llama/llama-4-maverick-17b-128e-instruct", "llama-3.1-8b-instant"]
PAUSE_SECONDES = 3
COLONNES = ["change_id", "lot", "niveau_llm3", "justification_llm3", "injection_detectee",
            "modele", "date_appel"]
NOM_PRUDENT = "6. Prudent (critique si modèle OU règles)"


# ---------------------------------------------------------------- les désaccords
def predictions_prudent():
    """Prédiction du modèle Prudent (entraînement strict) sur les 60 lignes de référence."""
    donnees = cmp.charger_donnees()
    reference = donnees[donnees["usage"] == "reference"].reset_index(drop=True)
    strict = donnees[(donnees["usage"] == "entrainement")
                     & ~donnees["doc_id"].isin(set(reference["doc_id"]))].reset_index(drop=True)
    reference["prudent"] = cmp.APPROCHES[NOM_PRUDENT]().entrainer(strict).predire(reference)
    return reference


def desaccords():
    """Alertes que Prudent classe critiques et que Gemini ne confirme pas."""
    avis = pd.read_csv(FICHIER_AVIS2, dtype=str, keep_default_na=False)
    ref = predictions_prudent()[["change_id", "prudent"]]
    avis = avis.merge(ref, on="change_id", how="left")
    avis.loc[avis["lot"] == "alerte", "prudent"] = "critique"   # les alertes sont critiques
    choix = avis[(avis["prudent"] == "critique") & (avis["niveau_llm"] != "")
                 & (avis["niveau_llm"] != "critique")][["change_id", "lot"]]
    textes = pd.read_parquet(cmp.FICHIER_CHANGEMENTS)[["change_id", "doc_id", "titre",
                                                      "actu_titre", "diff"]]
    return choix.merge(textes, on="change_id", how="left").fillna("")


# ---------------------------------------------------------------- appel à Groq
def choisir_modele(cle, demande):
    if demande:
        return demande
    reponse = requests.get(f"{URL_API}/models", headers={"Authorization": f"Bearer {cle}"},
                           timeout=30)
    reponse.raise_for_status()
    dispo = [m["id"] for m in reponse.json().get("data", [])]
    for nom in PREFERES:
        if nom in dispo:
            return nom
    raise SystemExit("Aucun modèle préféré disponible. Choisissez-en un dans cette liste et "
                     "ajoutez GROQ_MODELE=... dans .env :\n" + "\n".join(sorted(dispo)))


OPTION_REFLEXION = {"reasoning_effort": "low"}


def appeler_groq(prompt, cle, modele):
    global OPTION_REFLEXION
    for tentative in range(5):
        corps = {"model": modele, "temperature": 0, "response_format": {"type": "json_object"},
                 "messages": [{"role": "user", "content": prompt}]}
        if OPTION_REFLEXION and "gpt-oss" in modele:
            corps.update(OPTION_REFLEXION)
        try:
            reponse = requests.post(f"{URL_API}/chat/completions", json=corps, timeout=(15, 120), allow_redirects=False,
                                    headers={"Authorization": f"Bearer {cle}"})
        except (requests.Timeout, requests.ConnectionError):
            print(f"   pas de réponse (essai {tentative + 1}/5), nouvel essai dans 20 s")
            time.sleep(20)
            continue
        if reponse.status_code == 400 and OPTION_REFLEXION and "reasoning" in reponse.text.lower():
            OPTION_REFLEXION = None
            continue
        if reponse.status_code in (429, 500, 503):
            attente = 20 * (tentative + 1)
            print(f"   serveur occupé ({reponse.status_code}), nouvel essai dans {attente} s")
            time.sleep(attente)
            continue
        if reponse.status_code >= 300:
            raise SystemExit(f"Erreur du fournisseur ({reponse.status_code})")
        try:
            return reponse.json()["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError, ValueError) as erreur:
            raise garde_llm.ReponseInvalide("réponse du modèle incomplète") from erreur
    raise SystemExit("Pas de réponse après 5 essais. Relancez plus tard : le script reprendra "
                     "là où il s'est arrêté.")


def lancer():
    env = {**avis2.lire_env(), **os.environ}
    cle = env.get("GROQ_API_KEY", "")
    if not cle:
        raise SystemExit("Clé absente : ajoutez GROQ_API_KEY=... dans le fichier .env")
    modele = choisir_modele(cle, env.get("GROQ_MODELE", ""))
    deja = set()
    if FICHIER_SORTIE.exists():
        deja = set(pd.read_csv(FICHIER_SORTIE, dtype=str)["change_id"])
    a_faire = desaccords()
    a_faire = a_faire[~a_faire["change_id"].isin(deja)]
    print(f"{len(deja)} déjà faits, {len(a_faire)} désaccords à examiner pour le modèle {modele}")
    nouveau = not FICHIER_SORTIE.exists()
    with open(FICHIER_SORTIE, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        if nouveau:
            ecrivain.writeheader()
        for n, ligne in enumerate(a_faire.to_dict("records"), start=1):
            resultat = garde_llm.examiner(
                avis2.texte_du_changement(ligne), avis2.GRILLE,
                lambda prompt: appeler_groq(prompt, cle, modele))
            ecrivain.writerow({"change_id": ligne["change_id"], "lot": ligne["lot"],
                               "niveau_llm3": resultat["niveau"],
                               "justification_llm3": resultat["justification"],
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
def vote(prudent, gemini, troisieme):
    """Décision finale selon la règle fixée à l'avance."""
    if prudent == "critique" and gemini not in ("", "critique"):
        return "critique" if troisieme == "critique" else gemini
    return prudent


def evaluer():
    ref = predictions_prudent()
    avis = pd.read_csv(FICHIER_AVIS2, dtype=str, keep_default_na=False)
    trois = pd.read_csv(FICHIER_SORTIE, dtype=str, keep_default_na=False)
    ref = ref.merge(avis[["change_id", "niveau_llm"]], on="change_id", how="left")
    ref = ref.merge(trois[["change_id", "niveau_llm3"]], on="change_id", how="left").fillna("")
    deux = ref.apply(lambda r: vote(r["prudent"], r["niveau_llm"], ""), axis=1)
    final = ref.apply(lambda r: vote(r["prudent"], r["niveau_llm"], r["niveau_llm3"]), axis=1)
    lignes = []
    for nom, pred in [("Prudent seul", ref["prudent"]), ("Prudent + Gemini", deux),
                      ("Prudent + Gemini + 3e modèle (vote 2 sur 3)", final)]:
        m = cmp.mesurer(ref["niveau_final"], pred)
        faux = int(((pred == "critique") & (ref["niveau_final"] != "critique")).sum())
        vrais = int(((pred == "critique") & (ref["niveau_final"] == "critique")).sum())
        lignes.append({"Approche": nom, **{k: round(v, 3) for k, v in m.items()},
                       "Critiques trouvés (sur 21)": vrais, "Fausses alertes": faux})
    tableau = pd.DataFrame(lignes)
    relus_ref = int((ref["niveau_llm3"] != "").sum())
    alertes = trois[trois["lot"] == "alerte"]
    gardees = int((alertes["niveau_llm3"] == "critique").sum())
    texte = ["# Troisième avis : vote à la majorité", "",
             f"Modèle : {', '.join(sorted(set(trois['modele'])))} (Groq) · textes publics du "
             "BOFiP uniquement · règle fixée avant la mesure (voir `06_troisieme_avis_llm.py`).", "",
             "## Évaluation sur les 60 lignes de référence", "",
             f"Désaccords Prudent / Gemini relus par le troisième modèle : {relus_ref}.", "",
             tableau.to_markdown(index=False), "",
             "## Alertes critiques actuelles", "",
             f"- Alertes « à revoir » relues : {len(alertes)} ; remises en critique par le vote : "
             f"{gardees}.",
             f"- Injections de prompt détectées : {int((trois['injection_detectee'] != '').sum())}.", "",
             "## Limites", "",
             "- 60 lignes de test : un écart d'un ou deux cas change nettement les chiffres.",
             "- Les étiquettes de référence ont été préparées avec l'aide d'un LLM (Claude) ; "
             "une vérification humaine reste nécessaire.", ""]
    RAPPORT.write_text("\n".join(texte), encoding="utf-8")
    print(tableau.to_string(index=False))


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parseur.add_argument("--evaluer", action="store_true", help="évaluer sans appeler l'API")
    if parseur.parse_args().evaluer:
        evaluer()
    else:
        lancer()
