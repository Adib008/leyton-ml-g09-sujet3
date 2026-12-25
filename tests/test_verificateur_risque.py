"""Tests du vérificateur de risque de contrôle fiscal."""
import pytest

from src.simulateur.moteur import ProfilClient, calculer
from src.simulateur.portefeuille import charger_portefeuille
from src.simulateur.verificateur_risque import Declaration, declarations_fictives, verifier

CLIENT = ProfilClient(nom="Démo", personnel_chercheurs=600_000, personnel_jeunes_docteurs=80_000,
                      dotations_amortissements=120_000, brevets=40_000, veille_technologique=25_000)


def declaration_juste(annee=2025):
    r = calculer(CLIENT, f"{annee}-06-30")
    forfait = 0.40 if annee >= 2025 else 0.43
    return Declaration(annee, forfait, r.credit_cir, r.credit_cii)


def titres(v, niveau="anomalie"):
    return [c.titre for c in v.constats if c.niveau == niveau]


def test_declaration_correcte_risque_faible():
    v = verifier(CLIENT, declaration_juste())
    assert titres(v) == [] and v.risque == "Faible" and v.montant_en_jeu == 0


def test_ancien_modele_2024_en_2025():
    ancien = calculer(CLIENT, "2024-12-31")
    d = Declaration(2025, 0.43, ancien.credit_cir, brevets_declares=40_000, veille_declaree=25_000,
                    jeunes_docteurs_au_double=True)
    v = verifier(CLIENT, d)
    t = titres(v)
    assert "Mauvais forfait de fonctionnement" in t
    assert "Brevets déclarés alors qu'ils sont exclus" in t
    assert "Veille technologique déclarée alors qu'elle est exclue" in t
    assert "Jeunes docteurs encore comptés au double" in t
    assert v.risque == "Élevé"


def test_montant_en_jeu_egal_a_l_ecart_global():
    # Pas de double comptage : le montant en jeu est l'écart déclaré - calculé
    ancien = calculer(CLIENT, "2024-12-31")
    juste = calculer(CLIENT, "2025-06-30")
    v = verifier(CLIENT, Declaration(2025, 0.43, ancien.credit_cir, brevets_declares=40_000))
    assert v.montant_en_jeu == pytest.approx(ancien.credit_cir - juste.credit_cir)


def test_forfait_43_correct_en_2024():
    v = verifier(CLIENT, declaration_juste(2024))
    assert "Mauvais forfait de fonctionnement" not in titres(v)


def test_plafond_veille_depasse_avant_2025():
    r = calculer(CLIENT, "2024-06-30")
    v = verifier(CLIENT, Declaration(2024, 0.43, r.credit_cir, veille_declaree=90_000))
    assert "Plafond de veille technologique dépassé" in titres(v)


def test_cii_hors_pme():
    grand = ProfilClient(nom="Groupe", pme=False, personnel_chercheurs=1_000_000)
    r = calculer(grand, "2025-06-30")
    v = verifier(grand, Declaration(2025, 0.40, r.credit_cir, credit_cii_declare=50_000))
    assert "CII déclaré par une entreprise qui n'est pas une PME" in titres(v)


def test_sous_traitance_a_verifier():
    c = ProfilClient(nom="ST", personnel_chercheurs=1_000_000, sous_traitance=3_000_000)
    r = calculer(c, "2025-06-30")
    v = verifier(c, Declaration(2025, 0.40, r.credit_cir))
    assert "Sous-traitance au-dessus de 2 M€" in titres(v, "a_verifier")
    assert v.risque == "Moyen"


def test_exercice_encore_controlable():
    v = verifier(CLIENT, declaration_juste(2025), annee_controle=2026)
    assert "Exercice encore contrôlable" in titres(v, "info")


def test_demo_portefeuille_un_tiers_correct():
    verifs = [verifier(p, d) for _, p, d in declarations_fictives(charger_portefeuille())]
    assert len(verifs) == 25
    assert sum(v.montant_en_jeu == 0 for v in verifs) >= 8
