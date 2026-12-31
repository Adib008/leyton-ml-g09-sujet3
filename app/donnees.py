"""
Chargement et preparation des donnees du tableau de bord.

Ce module ne contient aucun code d'interface : il est teste a part
(tests/test_tableau_de_bord.py) et utilise par app/tableau_de_bord.py.

Sources (toutes dans le depot) :
  - data/processed/predictions_niveaux.csv : niveau predit pour chaque changement ;
  - data/processed/changements.parquet     : texte du changement (diff) ;
  - data/fictive/consultants.csv           : consultants FICTIFS ;
  - reports/alertes_critiques.csv          : décisions du dernier routage ;
  - reports/resumes/*.md                   : resumes periodiques ;
  - reports/resultats_comparaison_niveaux.md : evaluation des modeles ;
  - reports/journal_alertes.jsonl          : archive du premier lot simulé.
"""
import re
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from src.routage.resume_hebdomadaire import phrase_cle  # noqa: E402
from src.routage.decisions import avec_decisions, charger_avis, RELECTURE  # noqa: E402
from src.routage.router_alertes import (charger_consultants, charger_predictions,  # noqa: E402
                                       ecarts_journal, en_liste, router)
from src.securite.integrite import calculer, comparer, lire_manifeste, MANIFESTE  # noqa: E402
from src.securite.journal_alertes import JournalAlertes  # noqa: E402

FICHIER_PREDICTIONS = RACINE / "data" / "processed" / "predictions_niveaux.csv"
FICHIER_CHANGEMENTS = RACINE / "data" / "processed" / "changements.parquet"
FICHIER_ALERTES = RACINE / "reports" / "alertes_critiques.csv"
DOSSIER_RESUMES = RACINE / "reports" / "resumes"
FICHIER_RESULTATS = RACINE / "reports" / "resultats_comparaison_niveaux.md"
FICHIER_JOURNAL = RACINE / "reports" / "journal_decisions.jsonl"
FICHIER_AVIS_LLM = RACINE / "reports" / "deuxieme_avis_llm.csv"

NIVEAUX = ["critique", "informatif", "bruit"]
DISPOSITIFS = ["CIR", "CII", "CICo", "JEI"]


# ---------------------------------------------------------------- changements
def charger_changements():
    """Une ligne par changement, avec le niveau predit et la phrase « Ce qui change »."""
    predictions = pd.read_csv(FICHIER_PREDICTIONS, dtype=str, keep_default_na=False)
    for colonne in ["proba_critique", "proba_informatif", "proba_bruit"]:
        predictions[colonne] = pd.to_numeric(predictions[colonne]).fillna(0)
    predictions["date_new"] = pd.to_datetime(predictions["date_new"])
    predictions["liste_dispositifs"] = predictions["dispositifs"].apply(en_liste)
    predictions["dispositifs"] = predictions["liste_dispositifs"].apply(
        lambda liste: ", ".join(liste) or "aucun")
    diffs = pd.read_parquet(FICHIER_CHANGEMENTS, columns=["change_id", "diff"])
    predictions = predictions.merge(diffs, on="change_id", how="left")
    predictions["ce_qui_change"] = predictions["diff"].apply(phrase_cle)
    return actualiser_avis(predictions.drop(columns="diff"))


def actualiser_avis(changements):
    return avec_decisions(changements, charger_avis(FICHIER_AVIS_LLM))


def deuxieme_avis(changements):
    return actualiser_avis(changements)["deuxieme_avis"]


def filtrer(changements, niveaux=None, dispositifs=None, debut=None, fin=None,
            recherche=""):
    """Filtres du tableau de bord. dispositifs peut contenir « aucun »."""
    masque = pd.Series(True, index=changements.index)
    if niveaux:
        masque &= changements["niveau_predit"].isin(niveaux)
    if dispositifs:
        voulus = set(dispositifs)
        masque &= changements["liste_dispositifs"].apply(
            lambda liste: bool(set(liste) & voulus) or (not liste and "aucun" in voulus))
    if debut is not None:
        masque &= changements["date_new"] >= pd.Timestamp(debut)
    if fin is not None:
        masque &= changements["date_new"] <= pd.Timestamp(fin)
    if recherche:
        motif = re.escape(recherche.strip())
        masque &= (changements["titre"].str.contains(motif, case=False, regex=True)
                   | changements["doc_id"].str.contains(motif, case=False, regex=True))
    return changements[masque]


def chiffres_cles(changements):
    niveaux = changements["niveau_predit"].value_counts()
    return {
        "changements": len(changements),
        "critiques": int(niveaux.get("critique", 0)),
        "informatifs": int(niveaux.get("informatif", 0)),
        "bruit": int(niveaux.get("bruit", 0)),
        "dispositifs_leyton": int((changements["dispositifs"] != "aucun").sum()),
    }


def par_mois(changements):
    """Nombre de changements par mois et par niveau (pour le graphique)."""
    if changements.empty:
        return pd.DataFrame(columns=NIVEAUX)
    tableau = (changements.assign(mois=changements["date_new"].dt.to_period("M").astype(str))
               .pivot_table(index="mois", columns="niveau_predit", values="change_id",
                            aggfunc="count", fill_value=0))
    return tableau.reindex(columns=NIVEAUX, fill_value=0)


# ---------------------------------------------------------------- consultants
def charger_alertes():
    if not FICHIER_ALERTES.exists():
        return pd.DataFrame()
    return pd.read_csv(FICHIER_ALERTES, dtype=str, keep_default_na=False)


def charge_par_consultant():
    consultants = charger_consultants()
    alertes = charger_alertes()
    resultat = consultants[["consultant_id", "nom_fictif", "role", "canal_alerte",
                            "frequence_synthese"]].copy()
    resultat["dispositifs_suivis"] = consultants["dispositifs_suivis"].apply(", ".join)
    resultat["en_relecture"] = 0
    if alertes.empty:
        resultat["alertes_critiques"] = 0
        resultat["priorite_haute"] = 0
    else:
        resultat["en_relecture"] = resultat["consultant_id"].map(
            alertes[alertes["action"] == RELECTURE].groupby("consultant_id").size()
        ).fillna(0).astype(int)
        resultat["alertes_critiques"] = resultat["consultant_id"].map(
            alertes.groupby("consultant_id").size()).fillna(0).astype(int)
        resultat["priorite_haute"] = resultat["consultant_id"].map(
            alertes[alertes["priorite"] == "haute"].groupby("consultant_id").size()
        ).fillna(0).astype(int)
    return resultat


def lire_resume(consultant_id):
    chemin = DOSSIER_RESUMES / f"resume_{consultant_id}.md"
    return chemin.read_text(encoding="utf-8") if chemin.exists() else ""


# ---------------------------------------------------------------- modele
def lire_tableau_markdown(texte, titre):
    """Lit le premier tableau markdown qui suit un titre (## ou ###)."""
    debut = texte.find(titre)
    if debut < 0:
        return pd.DataFrame()
    lignes = []
    for ligne in texte[debut:].splitlines()[1:]:
        if ligne.startswith("|"):
            lignes.append(ligne)
        elif lignes:
            break
    if len(lignes) < 3:
        return pd.DataFrame()
    cellules = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lignes]
    tableau = pd.DataFrame(cellules[2:], columns=cellules[0])
    for colonne in tableau.columns:
        converti = pd.to_numeric(tableau[colonne], errors="coerce")
        if converti.notna().all():
            tableau[colonne] = converti
    return tableau


def resultats_modeles():
    if not FICHIER_RESULTATS.exists():
        return pd.DataFrame(), pd.DataFrame(), ""
    texte = FICHIER_RESULTATS.read_text(encoding="utf-8")
    evaluation = lire_tableau_markdown(texte, "## B. Évaluation finale")
    matrice = lire_tableau_markdown(texte, "### Matrice de confusion – approche retenue")
    if not matrice.empty:
        matrice = matrice.set_index(matrice.columns[0])
        matrice.index.name = None
    retenue = re.search(r"\*\*Approche retenue : (.+?)\*\*", texte)
    return evaluation, matrice, retenue.group(1) if retenue else ""


# ---------------------------------------------------------------- securite
def etat_securite():
    entrees, erreur = JournalAlertes(FICHIER_JOURNAL).inspecter()
    if not erreur:
        try:
            alertes = charger_alertes()
            predictions, _ = charger_predictions()
            critiques = predictions[predictions["niveau_predit"] == "critique"]
            attendu = router(critiques, charger_consultants(), charger_avis(FICHIER_AVIS_LLM))
            cles = ["change_id", "consultant_id"]
            colonnes = cles + ["action", "priorite", "deuxieme_avis", "niveau_llm", "canal"]
            def comparer_lot(table):
                return table[colonnes].sort_values(cles).reset_index(drop=True)
            if alertes.empty or not comparer_lot(attendu).equals(comparer_lot(alertes)):
                erreur = "Export à actualiser. Vérifier le lot et relancer le routage."
            elif ecarts_journal(attendu, entrees):
                erreur = "Décisions manquantes ou différentes pour le lot des douze derniers mois."
        except (ValueError, KeyError, OSError):
            erreur = "Impossible de rapprocher les décisions de leur export."
    try:
        empreintes = lire_manifeste()
        modifies, manquants, nouveaux = comparer(empreintes, calculer())
        detail = modifies + manquants + nouveaux
        if not empreintes:
            detail = ["manifeste vide"]
    except (ValueError, OSError):
        empreintes, detail = {}, ["manifeste ou données indisponibles"]
    return {
        "journal_ok": erreur is None,
        "journal_erreur": erreur,
        "journal_entrees": len(entrees),
        "journal": [dict(numero=e["numero"], date=e["horodatage"], **e["alerte"])
                    for e in entrees] if not erreur else [],
        "integrite_ok": not detail,
        "integrite_detail": detail,
        "fichiers": len(empreintes),
    }
