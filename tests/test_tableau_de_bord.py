"""Tests du tableau de bord : fonctions de donnees + lancement de l'application."""
import sys
from pathlib import Path

import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "app"))
import donnees  # noqa: E402


@pytest.fixture(scope="module")
def changements():
    return donnees.charger_changements()


def test_chaque_changement_a_un_niveau_et_une_phrase(changements):
    assert set(changements["niveau_predit"]) <= set(donnees.NIVEAUX)
    assert changements["ce_qui_change"].str.len().gt(0).all()


def test_filtre_par_niveau_et_dispositif(changements):
    choisis = donnees.filtrer(changements, niveaux=["critique"], dispositifs=["JEI"])
    assert (choisis["niveau_predit"] == "critique").all()
    assert choisis["liste_dispositifs"].apply(lambda d: "JEI" in d).all()


def test_filtre_aucun_dispositif(changements):
    choisis = donnees.filtrer(changements, dispositifs=["aucun"])
    assert len(choisis) and (choisis["dispositifs"] == "aucun").all()


def test_recherche_ne_plante_pas_avec_des_caracteres_speciaux(changements):
    donnees.filtrer(changements, recherche="(.*[")


def test_chiffres_cles_coherents(changements):
    chiffres = donnees.chiffres_cles(changements)
    assert chiffres["critiques"] + chiffres["informatifs"] + chiffres["bruit"] \
        == chiffres["changements"]


def test_lecture_des_resultats_du_modele():
    evaluation, matrice, retenue = donnees.resultats_modeles()
    assert "F1 macro" in evaluation.columns and retenue
    assert matrice.shape == (3, 3)


def test_etat_securite():
    etat = donnees.etat_securite()
    assert etat["journal_ok"] and etat["integrite_ok"]


def test_l_application_se_lance_sans_erreur():
    from streamlit.testing.v1 import AppTest
    application = AppTest.from_file(str(RACINE / "app" / "tableau_de_bord.py"),
                                    default_timeout=60).run()
    assert not application.exception
    assert len(application.tabs) == 6
    labels = [m.label for m in application.metric]
    assert "Critiques" in labels and "Clients à risque élevé" in labels


def test_deuxieme_avis_ne_supprime_aucune_alerte(changements):
    assert set(changements["deuxieme_avis"]) <= {"", "confirmé", "à revoir"}
    relus = changements[changements["deuxieme_avis"] != ""]
    assert (relus["niveau_predit"] == "critique").all()
    assert (changements["deuxieme_avis"] == "à revoir").any()
