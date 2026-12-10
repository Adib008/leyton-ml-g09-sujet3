"""
Journal des alertes infalsifiable (chaine de hachage).

Pourquoi : chez Leyton, une alerte "critique" peut changer le conseil donne a
un client. Il faut pouvoir prouver plus tard quelle alerte a ete envoyee, a qui
et quand, et detecter si le journal a ete modifie apres coup.

Principe (comme une blockchain simplifiee) : chaque entree contient l'empreinte
SHA-256 de l'entree precedente. Si quelqu'un modifie ou supprime une ancienne
entree, toutes les empreintes suivantes ne correspondent plus.

Format : un fichier JSON Lines (une alerte par ligne).

Utilisation :
    journal = JournalAlertes("reports/journal_alertes.jsonl")
    journal.ajouter({"change_id": "...", "niveau": "critique",
                     "consultant": "C01", "canal": "email"})
    ok, erreur = journal.verifier()
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

GENESE = "0" * 64   # empreinte "precedente" de la toute premiere entree
CHAMPS_OBLIGATOIRES = {"change_id", "niveau", "consultant"}


def _empreinte(entree):
    contenu = {k: v for k, v in entree.items() if k != "empreinte"}
    texte = json.dumps(contenu, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


class JournalAlertes:
    def __init__(self, chemin):
        self.chemin = Path(chemin)

    def lire(self):
        if not self.chemin.exists():
            return []
        with open(self.chemin, encoding="utf-8") as fichier:
            return [json.loads(ligne) for ligne in fichier if ligne.strip()]

    def ajouter(self, alerte, horodatage=None):
        manquants = CHAMPS_OBLIGATOIRES - set(alerte)
        if manquants:
            raise ValueError(f"Champs manquants : {sorted(manquants)}")
        entrees = self.lire()
        entree = {
            "numero": len(entrees) + 1,
            "horodatage": horodatage or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "alerte": alerte,
            "precedente": entrees[-1]["empreinte"] if entrees else GENESE,
        }
        entree["empreinte"] = _empreinte(entree)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        with open(self.chemin, "a", encoding="utf-8") as fichier:
            fichier.write(json.dumps(entree, ensure_ascii=False) + "\n")
        return entree

    def verifier(self):
        """Retourne (True, None) si la chaine est intacte, sinon (False, explication)."""
        precedente = GENESE
        for position, entree in enumerate(self.lire(), start=1):
            if entree.get("numero") != position:
                return False, f"entrée {position} : numérotation cassée (suppression ?)"
            if entree.get("precedente") != precedente:
                return False, f"entrée {position} : lien avec l'entrée précédente cassé"
            if _empreinte(entree) != entree.get("empreinte"):
                return False, f"entrée {position} : contenu modifié après coup"
            precedente = entree["empreinte"]
        return True, None
