"""Tests du portefeuille de clients fictifs et de l'impact des réformes."""
import pytest

from src.simulateur.generer_portefeuille import COLONNES, generer
from src.simulateur.moteur import ProfilClient
from src.simulateur.portefeuille import (FICHIER_PORTEFEUILLE, REFORMES, charger_portefeuille,
                                         frise_portefeuille, impact_reforme, par_consultant,
                                         synthese)


@pytest.fixture(scope="module")
def portefeuille():
    return charger_portefeuille()


def test_csv_identique_au_generateur():
    # Le fichier du dépôt doit être exactement celui produit par le générateur (graine fixe)
    import csv
    with open(FICHIER_PORTEFEUILLE, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    attendu = generer()
    assert [l["client_id"] for l in lignes] == [c["client_id"] for c in attendu]
    assert lignes[0].keys() == set(COLONNES)
    assert float(lignes[0]["personnel_chercheurs"]) == attendu[0]["personnel_chercheurs"]


def test_portefeuille_25_clients_fictifs(portefeuille):
    assert len(portefeuille) == 25
    ids = [infos["client_id"] for infos, _ in portefeuille]
    assert len(set(ids)) == 25
    assert all(p.nom.startswith("Client fictif") for _, p in portefeuille)


def test_cii_reserve_aux_pme(portefeuille):
    for infos, p in portefeuille:
        if not p.pme:
            assert p.cii_personnel == p.cii_amortissements == p.cii_autres == 0


def test_consultants_existent(portefeuille):
    import csv
    from src.simulateur.portefeuille import RACINE
    with open(RACINE / "data" / "fictive" / "consultants.csv", encoding="utf-8") as f:
        connus = {l["consultant_id"] for l in csv.DictReader(f)}
    assert {infos["consultant_id"] for infos, _ in portefeuille} <= connus


def test_lf2020_fait_perdre_tout_le_monde(portefeuille):
    # Forfait de fonctionnement 50 % -> 43 % : aucun client ne peut y gagner
    lignes = impact_reforme(portefeuille, *REFORMES[list(REFORMES)[0]])
    assert all(l["ecart_total"] < 0 for l in lignes)


def test_lf2025_aucun_gagnant(portefeuille):
    lignes = impact_reforme(portefeuille, *REFORMES[list(REFORMES)[2]])
    assert synthese(lignes)["nb_gagnants"] == 0


def test_tri_du_plus_touche_au_moins_touche(portefeuille):
    lignes = impact_reforme(portefeuille, "2024-12-31", "2025-06-30")
    ecarts = [l["ecart_total"] for l in lignes]
    assert ecarts == sorted(ecarts)


def test_reforme_sans_changement_donne_zero(portefeuille):
    # Deux dates dans le même régime : aucun écart
    lignes = impact_reforme(portefeuille, "2021-03-01", "2022-09-01")
    assert synthese(lignes) == {"nb_clients": 25, "nb_touches": 0, "nb_perdants": 0,
                                "nb_gagnants": 0, "ecart_total": 0}


def test_somme_par_consultant_egale_total(portefeuille):
    lignes = impact_reforme(portefeuille, "2024-12-31", "2025-06-30")
    total = sum(v["ecart_total"] for v in par_consultant(lignes).values())
    assert total == pytest.approx(synthese(lignes)["ecart_total"])


def test_exemple_chiffre_lf2025():
    # Client de la démo : 471 900 € -> 367 600 €, soit -104 300 €
    client = ProfilClient(nom="Démo", personnel_chercheurs=600_000, personnel_jeunes_docteurs=80_000,
                          dotations_amortissements=120_000, brevets=40_000,
                          veille_technologique=25_000, subventions=50_000,
                          cii_personnel=150_000, cii_amortissements=20_000)
    lignes = impact_reforme([({"client_id": "X", "secteur": "", "taille": "PME",
                               "consultant_id": "C01"}, client)], "2024-12-31", "2025-06-30")
    assert lignes[0]["ecart_total"] == pytest.approx(-104_300)


def test_frise_sept_annees(portefeuille):
    frise = frise_portefeuille(portefeuille)
    assert [p["annee"] for p in frise] == [str(a) for a in range(2019, 2026)]
    assert frise[-1]["credit_total"] < frise[0]["credit_total"]
