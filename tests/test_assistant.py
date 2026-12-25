"""Tests de l'assistant de questions (sans modèle de langage)."""
import pytest

from src.assistant.questions import EXEMPLES, normaliser, repondre
from src.simulateur.portefeuille import charger_portefeuille


@pytest.fixture(scope="module")
def clients():
    return charger_portefeuille()


def test_normaliser_enleve_accents_et_ponctuation():
    assert normaliser("Risque ÉLEVÉ ?") == "risque eleve  "


@pytest.mark.parametrize("question", EXEMPLES)
def test_tous_les_exemples_ont_une_reponse_sourcee(question, clients):
    r = repondre(question, clients)
    assert r["compris"] and r["texte"] and r["source"]


def test_client_qui_perd_le_plus_en_2025(clients):
    r = repondre("Quel client perd le plus en 2025 ?", clients)
    assert "Client fictif 05" in r["texte"] and len(r["tableau"]) == 5


def test_regle_brevets_2025_et_2024(clients):
    assert "**non**" in repondre("Les brevets sont-ils éligibles en 2025 ?", clients)["texte"]
    assert "**oui**" in repondre("Les brevets sont-ils éligibles en 2024 ?", clients)["texte"]


def test_parametre_incertain_signale(clients):
    assert "à confirmer" in repondre("taux du CII en 2023", clients)["texte"]


def test_annee_sans_reforme_dit_ce_qu_il_fait(clients):
    assert "pas de réforme 2019" in repondre("qui perd le plus en 2019", clients)["texte"]


def test_client_inconnu(clients):
    assert "CL01 à CL25" in repondre("détail du client 40", clients)["texte"]


def test_question_hors_sujet_n_invente_rien(clients):
    r = repondre("Quelle est la capitale de l'Italie ?", clients)
    assert not r["compris"] and "pas compris" in r["texte"]


def test_texte_vide_donne_l_aide(clients):
    assert "Exemples" in repondre("   ", clients)["texte"]
