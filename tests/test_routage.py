"""Tests du routage des alertes (donnees fictives, sans reseau)."""
import pandas as pd

from src.routage.router_alertes import (action_pour, destinataires, en_liste, envoyer,
                                        priorite, router)
from src.securite.journal_alertes import JournalAlertes


def consultants_test():
    return pd.DataFrame({
        "consultant_id": ["C01", "C03", "C06"],
        "role": ["Expert fiscal CIR", "Expert JEI", "Responsable veille"],
        "dispositifs_suivis": [["CIR", "CICo"], ["JEI"], ["CIR", "CII", "CICo", "JEI"]],
        "canal_alerte": ["email", "email", "tableau_de_bord"],
        "frequence_synthese": ["hebdomadaire", "hebdomadaire", "mensuelle"],
    })


def changement(change_id, niveau, dispositifs, proba=0.5):
    return {"change_id": change_id, "date_new": pd.Timestamp("2026-11-18"), "doc_id": "BOI-X",
            "titre": "t", "dispositifs": dispositifs, "niveau_predit": niveau,
            "raison_critique": "modèle", "proba_critique": proba,
            "source_url": "https://bofip.impots.gouv.fr/x"}


def test_en_liste():
    assert en_liste("CIR;CICo") == ["CIR", "CICo"]
    assert en_liste("") == [] and en_liste(float("nan")) == []


def test_alerte_jei_jamais_envoyee_a_l_expert_cir():
    ids = set(destinataires(["JEI"], consultants_test())["consultant_id"])
    assert ids == {"C03", "C06"}


def test_sans_dispositif_va_au_responsable_veille():
    ids = set(destinataires([], consultants_test())["consultant_id"])
    assert ids == {"C06"}


def test_action_selon_niveau():
    assert action_pour("critique") == "relecture_humaine"
    assert action_pour("critique", "confirmé") == "alerte_immediate"
    assert action_pour("informatif") == "synthese"
    assert action_pour("bruit") == "archive"


def test_priorite():
    assert priorite(pd.Series(changement("a", "critique", ["CIR"]))) == "haute"
    assert priorite(pd.Series(changement("b", "critique", [], proba=0.9))) == "haute"
    assert priorite(pd.Series(changement("c", "critique", [], proba=0.3))) == "normale"
    assert priorite(pd.Series(changement("d", "informatif", ["CIR"]))) == ""


def test_router_ignore_le_bruit_et_utilise_le_bon_canal():
    predictions = pd.DataFrame([changement("a", "critique", ["CIR"]),
                                changement("b", "informatif", ["JEI"]),
                                changement("c", "bruit", ["CIR"])])
    alertes = router(predictions, consultants_test(), avis={"a": ("critique", "test")})
    assert "c" not in set(alertes["change_id"])
    critique = alertes[alertes["change_id"] == "a"].set_index("consultant_id")
    assert set(critique.index) == {"C01", "C06"}
    assert critique.loc["C06", "canal"] == "tableau_de_bord"
    synthese = alertes[alertes["change_id"] == "b"].set_index("consultant_id")
    assert synthese.loc["C06", "canal"] == "synthese_mensuelle"


def test_pas_de_doublon_et_journal_intact(tmp_path):
    predictions = pd.DataFrame([changement("a", "critique", ["CIR"])])
    alertes = router(predictions, consultants_test(), avis={"a": ("critique", "test")})
    journal = JournalAlertes(tmp_path / "journal.jsonl")
    assert envoyer(alertes, journal) == 2      # C01 et C06
    assert envoyer(alertes, journal) == 0      # deuxieme passage : rien de renvoye
    assert journal.verifier() == (True, None)
