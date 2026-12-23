"""Tests du moteur de calcul (exemples chiffrés du BOFiP et cas limites)."""
import pytest

from src.simulateur.moteur import ProfilClient, calculer, comparer, evolution, regime_a, REGLES


def ligne(resultat, poste):
    return next(l for l in resultat.lignes_cir if l.poste == poste)


def test_exemple_bofip_forfait_43():
    # BOI-BIC-RICI-10-10-20-25 (2021) : « 1 000 000 x 43 % = 430 000 € »
    r = calculer(ProfilClient(personnel_chercheurs=1_000_000), "2022-06-30")
    assert ligne(r, "Fonctionnement (forfait personnel)").montant == pytest.approx(430_000)


def test_exemple_bofip_amortissements_75():
    # « 200 000 x 75 % = 150 000 € »
    r = calculer(ProfilClient(dotations_amortissements=200_000), "2025-06-30")
    assert ligne(r, "Fonctionnement (forfait amortissements)").montant == pytest.approx(150_000)


def test_forfait_selon_la_date():
    client = ProfilClient(personnel_chercheurs=100_000)
    forfaits = {d: ligne(calculer(client, d), "Fonctionnement (forfait personnel)").montant
                for d in ("2019-12-31", "2020-01-01", "2025-02-14", "2025-02-15")}
    assert forfaits == pytest.approx({"2019-12-31": 50_000, "2020-01-01": 43_000,
                                      "2025-02-14": 43_000, "2025-02-15": 40_000})


def test_taux_au_dela_de_100_millions():
    # 100 M€ x 30 % + 200 M€ x 5 % = 40 M€
    r = calculer(ProfilClient(personnel_chercheurs=300_000_000 / 1.40), "2025-06-30")
    assert r.credit_cir == pytest.approx(40_000_000, rel=1e-6)


def test_taux_dom():
    r = calculer(ProfilClient(personnel_chercheurs=100_000, dom=True), "2025-06-30")
    assert r.credit_cir == pytest.approx(140_000 * 0.50)


def test_loi_de_finances_2025_brevets_veille_jeunes_docteurs():
    client = ProfilClient(brevets=10_000, veille_technologique=100_000,
                          personnel_jeunes_docteurs=50_000)
    avant, apres = calculer(client, "2024-06-30"), calculer(client, "2025-06-30")
    assert ligne(avant, "Brevets").montant == 10_000 and ligne(apres, "Brevets").montant == 0
    assert ligne(avant, "Veille technologique").montant == 60_000      # plafond
    assert ligne(apres, "Veille technologique").montant == 0
    assert ligne(avant, "Personnel jeunes docteurs").montant == 100_000  # double
    assert ligne(apres, "Personnel jeunes docteurs").montant == 50_000


def test_subventions_deduites_et_assiette_jamais_negative():
    r = calculer(ProfilClient(personnel_chercheurs=10_000, subventions=1_000_000), "2025-06-30")
    assert r.assiette_cir == 0 and r.credit_cir == 0


def test_plafond_sous_traitance():
    r = calculer(ProfilClient(sous_traitance=5_000_000, sous_traitance_lien_dependance=True),
                 "2025-06-30")
    assert ligne(r, "Sous-traitance").montant == 2_000_000


def test_cii_plafond_et_taux():
    pme = ProfilClient(cii_personnel=1_000_000)
    assert calculer(pme, "2025-06-30").credit_cii == pytest.approx(80_000)
    assert calculer(ProfilClient(cii_personnel=1_000_000, dom=True),
                    "2025-06-30").credit_cii == pytest.approx(240_000)


def test_cii_reserve_aux_pme():
    r = calculer(ProfilClient(pme=False, cii_personnel=100_000), "2025-06-30")
    assert r.credit_cii == 0 and r.alertes


def test_cii_fonctionnement_inclus_jusqu_en_2022():
    client = ProfilClient(cii_personnel=100_000)
    assert calculer(client, "2021-06-30").assiette_cii == pytest.approx(143_000)
    assert calculer(client, "2023-06-30").assiette_cii == pytest.approx(100_000)


def test_comparer_et_evolution():
    client = ProfilClient(personnel_chercheurs=500_000, brevets=20_000)
    impact = comparer(client, "2024-06-30", "2025-06-30")
    # 500 000 x (43 % - 40 %) x 30 % + 20 000 x 30 % = 4 500 + 6 000
    assert impact["ecart_cir"] == pytest.approx(-10_500)
    frise = evolution(client, ["2019-06-30", "2022-06-30", "2025-06-30"])
    assert [p["cir"] for p in frise] == sorted([p["cir"] for p in frise], reverse=True)


def test_montant_negatif_refuse():
    with pytest.raises(ValueError):
        ProfilClient(personnel_chercheurs=-1)


def test_les_regimes_se_suivent_sans_trou():
    from datetime import date, timedelta
    for liste in (REGLES["cir"], REGLES["cii"]):
        for a, b in zip(liste, liste[1:]):
            assert date.fromisoformat(a["fin"]) + timedelta(days=1) == date.fromisoformat(b["debut"])
    assert regime_a(REGLES["cir"], "2014-12-31") is None
