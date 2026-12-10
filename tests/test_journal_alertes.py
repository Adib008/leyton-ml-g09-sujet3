"""Tests du journal des alertes (chaine de hachage)."""
import json

import pytest

from src.securite.journal_alertes import JournalAlertes

ALERTE = {"change_id": "BOI-BIC-RICI-10-10-20-40__2025-08-13", "niveau": "critique",
          "consultant": "C01", "canal": "email"}


def journal_rempli(tmp_path, n=3):
    journal = JournalAlertes(tmp_path / "journal.jsonl")
    for i in range(n):
        journal.ajouter(dict(ALERTE, consultant=f"C0{i + 1}"), horodatage=f"2026-12-1{i}T09:00:00")
    return journal


def reecrire(journal, entrees):
    journal.chemin.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entrees),
                              encoding="utf-8")


def test_journal_intact(tmp_path):
    assert journal_rempli(tmp_path).verifier() == (True, None)


def test_detecte_modification(tmp_path):
    journal = journal_rempli(tmp_path)
    entrees = journal.lire()
    entrees[0]["alerte"]["niveau"] = "bruit"
    reecrire(journal, entrees)
    ok, erreur = journal.verifier()
    assert not ok and "entrée 1" in erreur


def test_detecte_suppression(tmp_path):
    journal = journal_rempli(tmp_path)
    entrees = journal.lire()
    reecrire(journal, entrees[:1] + entrees[2:])
    assert not journal.verifier()[0]


def test_refuse_alerte_incomplete(tmp_path):
    with pytest.raises(ValueError):
        JournalAlertes(tmp_path / "j.jsonl").ajouter({"niveau": "critique"})
