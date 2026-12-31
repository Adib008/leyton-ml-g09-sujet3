"""Journal de simulation chaîné. Le rapprochement avec le lot attendu
complète le contrôle des empreintes. Garder une référence indépendante
pour pouvoir attester l'historique au-delà de la démonstration.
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
        manquants = {k for k in CHAMPS_OBLIGATOIRES
                     if not isinstance(alerte.get(k), str) or not alerte[k]}
        if manquants:
            raise ValueError(f"Champs manquants : {sorted(manquants)}")
        entrees = []
        if self.chemin.exists():
            entrees, erreur = self.inspecter()
            if erreur:
                raise ValueError(erreur)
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

    def inspecter(self):
        if not self.chemin.is_file():
            return [], "Journal absent"
        try:
            entrees = self.lire()
        except (OSError, ValueError):
            return [], "Journal illisible"
        return entrees, self.controler(entrees)[1]

    def verifier(self):
        _, erreur = self.inspecter()
        return erreur is None, erreur

    @staticmethod
    def controler(entrees):
        if not entrees:
            return False, "Journal vide"
        precedente = GENESE
        for position, entree in enumerate(entrees, start=1):
            if (not isinstance(entree, dict) or not isinstance(entree.get("alerte"), dict)
                    or not isinstance(entree.get("horodatage"), str)
                    or not all(isinstance(entree["alerte"].get(k), str) and entree["alerte"][k]
                               for k in CHAMPS_OBLIGATOIRES)):
                return False, f"entrée {position} : format illisible"
            if entree.get("numero") != position:
                return False, f"entrée {position} : numérotation cassée (suppression ?)"
            if entree.get("precedente") != precedente:
                return False, f"entrée {position} : lien avec l'entrée précédente cassé"
            if _empreinte(entree) != entree.get("empreinte"):
                return False, f"entrée {position} : contenu modifié après coup"
            precedente = entree["empreinte"]
        return True, None
