"""Tests du troisième avis (sans réseau)."""
import importlib.util
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("avis3", RACINE / "src" / "modeles" / "06_troisieme_avis_llm.py")
avis3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(avis3)


def test_vote_deux_sur_trois():
    assert avis3.vote("critique", "informatif", "critique") == "critique"
    assert avis3.vote("critique", "informatif", "bruit") == "informatif"
    assert avis3.vote("critique", "critique", "") == "critique"


def test_aucun_llm_ne_cree_d_alerte():
    assert avis3.vote("informatif", "critique", "critique") == "informatif"
    assert avis3.vote("bruit", "bruit", "critique") == "bruit"


def test_desaccords_seulement_critiques_non_confirmes():
    liste = avis3.desaccords()
    assert liste["change_id"].is_unique and len(liste) > 0
    assert set(liste["lot"]) <= {"reference", "alerte"}
