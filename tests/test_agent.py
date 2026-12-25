"""Tests de la vue agent et de l'onglet Impact et risque (sans lancer Streamlit)."""
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "app"))
import agent  # noqa: E402
import donnees  # noqa: E402

REFORME_2025 = list(agent.REFORMES)[-1]


@pytest.fixture(scope="module")
def clients():
    return agent.portefeuille()


def test_etapes_agent_coherentes(clients):
    changements = donnees.charger_changements()
    alertes = agent.alertes_chiffrees(clients)
    e = agent.etapes_agent(changements, alertes, clients, REFORME_2025)
    assert e["observer"]["changements"] == len(changements)
    assert e["calculer"]["impact"] < 0 and e["calculer"]["clients_touches"] == 25
    assert 0 < e["agir"]["risque_eleve"] <= 25


def test_tableau_portefeuille_25_lignes(clients):
    t = agent.tableau_portefeuille(clients, REFORME_2025)
    assert len(t) == 25 and set(t["risque"]) <= {"Élevé", "Moyen", "Faible"}


def test_detail_client_somme_des_lignes(clients):
    d = agent.detail_client(clients, "CL05", REFORME_2025)
    r = d["comparaison"]
    assert d["lignes"]["Après"].sum() == pytest.approx(r["apres"].assiette_cir)
    assert d["note_html"].startswith("<!doctype html>")
