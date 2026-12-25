"""
Données de la vue « agent » et de l'onglet « Impact et risque » du tableau de bord.

L'agent suit 4 étapes : OBSERVER (changements du BOFiP), COMPRENDRE (niveau
critique / informatif / bruit), CALCULER (impact en euros par client) et AGIR
(alertes aux consultants, risques de contrôle, notes clients).

Ce module ne contient que des fonctions simples, testées sans lancer Streamlit.
"""
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from src.assistant.questions import EXEMPLES as EXEMPLES_QUESTIONS  # noqa: E402,F401
from src.assistant.questions import repondre  # noqa: E402,F401
from src.simulateur.lien_veille import chiffrer_alertes  # noqa: E402
from src.simulateur.moteur import comparer  # noqa: E402
from src.simulateur.note_client import generer_note  # noqa: E402
from src.simulateur.portefeuille import (REFORMES, charger_portefeuille,  # noqa: E402
                                         impact_reforme, synthese)
from src.simulateur.verificateur_risque import declarations_fictives, verifier  # noqa: E402

FICHIER_PREDICTIONS = RACINE / "data" / "processed" / "predictions_niveaux.csv"
RAPPEL_CRITIQUE = 0.86       # évaluation stricte, reports/resultats_comparaison_niveaux.md
F1_MACRO = 0.69


def portefeuille():
    return charger_portefeuille()


def tableau_portefeuille(clients, reforme):
    """Impact d'une réforme client par client, avec le risque de contrôle 2025."""
    risques = {i["client_id"]: verifier(p, d) for i, p, d in declarations_fictives(clients)}
    lignes = impact_reforme(clients, *REFORMES[reforme])
    df = pd.DataFrame(lignes)
    df["risque"] = df["client_id"].map(lambda c: risques[c].risque)
    df["montant_en_jeu"] = df["client_id"].map(lambda c: risques[c].montant_en_jeu)
    return df[["client_id", "client", "secteur", "taille", "consultant_id", "credit_avant",
               "credit_apres", "ecart_total", "risque", "montant_en_jeu"]]


def detail_client(clients, client_id, reforme):
    """Comparaison avant / après, vérification du risque et note HTML d'un client."""
    infos, profil = next((i, p) for i, p in clients if i["client_id"] == client_id)
    declaration = next(d for i, _, d in declarations_fictives(clients) if i["client_id"] == client_id)
    verification = verifier(profil, declaration)
    r = comparer(profil, *REFORMES[reforme])
    lignes = pd.DataFrame(
        [{"Poste": l.poste, "Avant": l.montant} for l in r["avant"].lignes_cir]).merge(
        pd.DataFrame([{"Poste": l.poste, "Après": l.montant, "Source": l.source}
                      for l in r["apres"].lignes_cir]), on="Poste", how="outer").fillna(
        {"Avant": 0.0, "Après": 0.0, "Source": ""})
    lignes["Écart"] = lignes["Après"] - lignes["Avant"]
    lignes = lignes[(lignes["Avant"] != 0) | (lignes["Après"] != 0)]
    constats = pd.DataFrame([{"Niveau": c.niveau, "Constat": c.titre, "Détail": c.detail,
                              "Montant": c.montant_en_jeu, "Source": c.source}
                             for c in verification.constats])
    note = generer_note(infos, profil, reforme, verification)
    return {"infos": infos, "comparaison": r, "lignes": lignes, "verification": verification,
            "constats": constats, "note_html": note}


def alertes_chiffrees(clients):
    predictions = pd.read_csv(FICHIER_PREDICTIONS)
    return pd.DataFrame(chiffrer_alertes(predictions, clients))


def etapes_agent(changements, alertes, clients, reforme):
    """Les chiffres des 4 étapes de l'agent, pour la vue d'accueil."""
    critiques = int((changements["niveau_predit"] == "critique").sum())
    chiffrees = alertes[alertes["chiffre"]]
    s = synthese(impact_reforme(clients, *REFORMES[reforme]))
    verifs = [verifier(p, d) for _, p, d in declarations_fictives(clients)]
    return {
        "observer": {"changements": len(changements),
                     "documents": int(changements["doc_id"].nunique())},
        "comprendre": {"critiques": critiques, "rappel": RAPPEL_CRITIQUE, "f1": F1_MACRO},
        "calculer": {"alertes_chiffrees": len(chiffrees), "impact": s["ecart_total"],
                     "clients_touches": s["nb_touches"]},
        "agir": {"risque_eleve": sum(v.risque == "Élevé" for v in verifs),
                 "montant_en_jeu": round(sum(v.montant_en_jeu for v in verifs), 2),
                 "consultants": len({i["consultant_id"] for i, _ in clients})},
    }
