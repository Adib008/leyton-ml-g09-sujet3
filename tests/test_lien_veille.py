"""Tests du lien entre les alertes de veille et le simulateur d'impact."""
import pandas as pd
import pytest

from src.simulateur.lien_veille import chiffrer_alertes, est_chiffrable, transition
from src.simulateur.portefeuille import charger_portefeuille


def alerte(doc_id="BOI-BIC-RICI-10-10-20-25", date_old="2021-07-13", date_new="2025-08-13",
           dispositifs="CIR;CII"):
    return {"change_id": f"{doc_id}__{date_new}", "doc_id": doc_id, "date_old": date_old,
            "date_new": date_new, "dispositifs": dispositifs, "niveau_predit": "critique",
            "actu_titre": "Loi de finances pour 2025", "source_url": ""}


@pytest.fixture(scope="module")
def clients():
    return charger_portefeuille()


def test_alerte_lf2025_chiffrable():
    assert est_chiffrable(alerte()) == (True, "")


def test_credit_metiers_d_art_non_chiffre():
    # BOI-BIC-RICI-10-100 commence comme la série du CIR mais c'est un autre crédit
    ok, raison = est_chiffrable(alerte(doc_id="BOI-BIC-RICI-10-100"))
    assert not ok and "hors calcul" in raison


def test_dispositif_non_couvert():
    assert est_chiffrable(alerte(dispositifs="JEI"))[0] is False


def test_version_avant_2015_non_chiffree():
    ok, raison = est_chiffrable(alerte(date_old="2012-09-12", date_new="2014-04-04"))
    assert not ok and "2015" in raison


def test_meme_regime_non_chiffre():
    ok, raison = est_chiffrable(alerte(date_old="2021-07-13", date_new="2022-06-01"))
    assert not ok and "pas de changement" in raison


def test_transition_lisible():
    assert transition("2024-06-30", "2025-08-13") == ("CIR_2020_2025 -> CIR_2025 ; "
                                                      "CII_2023_2024 -> CII_2025")


def test_impact_lf2025_egal_au_rapport_portefeuille(clients):
    # Même couple de régimes que la réforme LF 2025 du rapport : -4 417 042 €
    df = pd.DataFrame([alerte(doc_id="BOI-BIC-RICI-10-10-40", date_old="2023-04-13")])
    ligne = chiffrer_alertes(df, clients)[0]
    assert ligne["chiffre"] and ligne["nb_clients_touches"] == 25
    assert ligne["impact_total"] == pytest.approx(-4_417_042, abs=1)


def test_alerte_non_chiffree_reste_dans_la_liste(clients):
    df = pd.DataFrame([alerte(), alerte(doc_id="BOI-BIC-AMT-20-30-30", dispositifs="CIR")])
    lignes = chiffrer_alertes(df, clients)
    assert len(lignes) == 2
    assert [l["chiffre"] for l in lignes] == [True, False]
