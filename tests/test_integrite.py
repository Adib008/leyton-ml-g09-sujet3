"""Tests du manifeste d'integrite des donnees."""
from src.securite.integrite import (calculer, comparer, ecrire_manifeste, lire_manifeste)


def test_detecte_une_modification(tmp_path):
    (tmp_path / "a.csv").write_text("id,niveau\n1,critique\n", encoding="utf-8")
    (tmp_path / "b.csv").write_text("id\n2\n", encoding="utf-8")
    manifeste = tmp_path / "MANIFEST.sha256"
    ecrire_manifeste(calculer(tmp_path), manifeste)

    (tmp_path / "a.csv").write_text("id,niveau\n1,bruit\n", encoding="utf-8")   # falsification
    (tmp_path / "b.csv").unlink()                                               # suppression
    (tmp_path / "c.csv").write_text("x\n", encoding="utf-8")                     # ajout

    modifies, manquants, nouveaux = comparer(lire_manifeste(manifeste), calculer(tmp_path))
    assert modifies == ["a.csv"] and manquants == ["b.csv"] and nouveaux == ["c.csv"]


def test_fins_de_ligne_windows_ignorees(tmp_path):
    (tmp_path / "a.csv").write_bytes(b"id\n1\n")
    avant = calculer(tmp_path)
    (tmp_path / "a.csv").write_bytes(b"id\r\n1\r\n")
    assert calculer(tmp_path) == avant
