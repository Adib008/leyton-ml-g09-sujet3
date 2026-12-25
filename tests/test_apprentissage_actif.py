"""Tests des 218 changements annotés par apprentissage actif."""
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
ACTIF = pd.read_csv(RACINE / "data" / "annotation" / "apprentissage_actif.csv", dtype=str,
                    keep_default_na=False)
OR = pd.read_csv(RACINE / "data" / "annotation" / "jeu_or_final.csv", dtype=str,
                 keep_default_na=False)


def test_218_lignes_uniques_et_deux_lots():
    assert len(ACTIF) == 218 and ACTIF["change_id"].is_unique
    assert ACTIF["lot"].value_counts().to_dict() == {"incertitude": 150, "domaine_leyton": 68}


def test_etiquettes_valides_et_justifiees():
    assert set(ACTIF["niveau_methode_b"]) == {"critique", "informatif", "bruit"}
    assert ACTIF["justification_b"].str.len().gt(5).all()


def test_aucun_doublon_avec_le_jeu_or():
    assert not ACTIF["change_id"].isin(OR["change_id"]).any()


def test_reference_reste_independante():
    docs_reference = set(OR.loc[OR["usage"] == "reference", "doc_id"])
    assert not ACTIF["doc_id"].isin(docs_reference).any()


def test_jeu_or_inchange_301_lignes():
    assert len(OR) == 301
