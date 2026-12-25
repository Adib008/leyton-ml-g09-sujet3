"""Tests de la note d'impact client."""
from src.simulateur.moteur import ProfilClient
from src.simulateur.note_client import generer_note, generer_notes

INFOS = {"client_id": "X", "consultant_id": "C01"}
CLIENT = ProfilClient(nom="Démo", personnel_chercheurs=600_000, personnel_jeunes_docteurs=80_000,
                      dotations_amortissements=120_000, brevets=40_000, veille_technologique=25_000,
                      subventions=50_000, cii_personnel=150_000, cii_amortissements=20_000)


def test_note_contient_les_chiffres_de_la_demo():
    page = generer_note(INFOS, CLIENT, jour="2026-12-25")
    assert "471 900 €" in page and "367 600 €" in page and "-104 300 €" in page


def test_note_contient_avertissement_et_validation():
    page = generer_note(INFOS, CLIENT)
    assert "Estimation indicative" in page and "Validation du consultant" in page


def test_texte_echappe_contre_injection_html():
    piege = ProfilClient(nom="<script>alert(1)</script>", personnel_chercheurs=100_000)
    page = generer_note(INFOS, piege)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_notes_des_5_clients_les_plus_touches(tmp_path):
    chemins = generer_notes(5, dossier=tmp_path)
    assert len(chemins) == 5
    assert all(c.read_text(encoding="utf-8").startswith("<!doctype html>") for c in chemins)
