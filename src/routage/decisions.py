"""Même décision pour le routage, la simulation et les vues Streamlit."""
from pathlib import Path

import pandas as pd

from src.securite.garde_llm import NIVEAUX

FICHIER_AVIS = Path(__file__).resolve().parents[2] / "reports" / "deuxieme_avis_llm.csv"
IMMEDIATE = "alerte_immediate"
RELECTURE = "relecture_humaine"


def charger_avis(chemin=FICHIER_AVIS):
    """Une décision ambiguë ne vaut jamais confirmation."""
    if not chemin.is_file():
        return {}
    try:
        table = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    except (OSError, ValueError):
        return {}
    if not {"change_id", "niveau_llm", "injection_detectee"} <= set(table):
        return {}
    avis = {}
    for ligne in table.to_dict("records"):
        identifiant = ligne["change_id"]
        niveau = ligne["niveau_llm"]
        justification = ligne.get("justification_llm", "").strip()
        if identifiant in avis:
            niveau, motif = "", "Plusieurs avis pour un même changement"
        elif ligne["injection_detectee"].strip():
            niveau, motif = "", "Instruction suspecte signalée"
        elif niveau not in NIVEAUX:
            niveau, motif = "", "Réponse absente ou refusée"
        else:
            motif = justification or "Justification historique non enregistrée"
        avis[identifiant] = (niveau, motif)
    return avis


def action_pour(niveau, statut=""):
    if niveau == "critique":
        return IMMEDIATE if statut == "confirmé" else RELECTURE
    return "synthese" if niveau == "informatif" else "archive"


def decision(niveau, identifiant, avis):
    """Les avis hors alerte critique ne modifient jamais le niveau de départ."""
    statut, proposition, motif = "", "", ""
    if niveau == "critique":
        if identifiant in avis:
            proposition, motif = avis[identifiant]
            statut = "confirmé" if proposition == "critique" else "à revoir"
        else:
            motif = "Aucun avis disponible"
    return {"deuxieme_avis": statut, "niveau_llm": proposition,
            "motif_avis": motif, "action": action_pour(niveau, statut)}


def avec_decisions(changements, avis):
    lignes = [decision(n, i, avis) for n, i in
              zip(changements["niveau_predit"], changements["change_id"])]
    colonnes = ["deuxieme_avis", "niveau_llm", "motif_avis", "action"]
    decisions = pd.DataFrame(lignes, index=changements.index, columns=colonnes)
    return changements.assign(**{c: decisions[c] for c in colonnes})
