"""
Génère le portefeuille de 25 clients FICTIFS utilisé par le simulateur.

Aucune entreprise réelle : les noms sont des codes ("Client fictif 01") et les
montants sont tirés au hasard (graine fixe, donc le fichier est reproductible)
dans des fourchettes réalistes selon la taille de l'entreprise.

Chaque client est rattaché à un consultant fictif (data/fictive/consultants.csv)
dont les secteurs correspondent.

Utilisation :
    python src/simulateur/generer_portefeuille.py
    python src/securite/integrite.py creer   # puis pousser le manifeste avec le CSV
"""
import csv
import random
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "data" / "fictive" / "portefeuille_clients.csv"
GRAINE = 2026

# (secteur, consultant, taille) : 25 clients, 3 tailles
COMPOSITION = [
    ("Industrie", "C01", "PME"), ("Industrie", "C01", "ETI"), ("Industrie", "C07", "Grand groupe"),
    ("Énergie", "C01", "ETI"), ("Énergie", "C01", "Grand groupe"),
    ("Automobile", "C07", "ETI"), ("Automobile", "C07", "Grand groupe"),
    ("Numérique", "C02", "PME"), ("Numérique", "C02", "PME"), ("Numérique", "C04", "PME"),
    ("Numérique", "C04", "ETI"),
    ("Santé", "C02", "PME"), ("Santé", "C05", "PME"), ("Santé", "C05", "ETI"),
    ("Startups", "C03", "PME"), ("Startups", "C03", "PME"), ("Startups", "C03", "PME"),
    ("Startups", "C03", "PME"),
    ("Électronique", "C04", "PME"), ("Électronique", "C04", "ETI"),
    ("Agroalimentaire", "C05", "PME"), ("Agroalimentaire", "C05", "PME"),
    ("Industrie", "C07", "PME"), ("Santé", "C02", "PME"), ("Énergie", "C01", "PME"),
]
CLIENTS_DOM = {21, 25}     # deux PME situées en outre-mer

# Fourchettes de dépenses annuelles (euros) selon la taille
PERSONNEL = {"PME": (150_000, 900_000), "ETI": (1_500_000, 6_000_000),
             "Grand groupe": (20_000_000, 80_000_000)}

COLONNES = ["client_id", "nom_fictif", "secteur", "taille", "consultant_id", "pme", "dom",
            "personnel_chercheurs", "personnel_jeunes_docteurs", "dotations_amortissements",
            "sous_traitance", "sous_traitance_lien_dependance", "brevets",
            "veille_technologique", "subventions", "cii_personnel", "cii_amortissements",
            "cii_autres"]


def arrondi(x, pas=5_000):
    return int(round(x / pas) * pas)


def generer_client(numero, secteur, consultant, taille, alea):
    personnel = arrondi(alea.uniform(*PERSONNEL[taille]))
    pme = taille == "PME"
    a_jeunes_docteurs = alea.random() < (0.6 if secteur in ("Startups", "Santé") else 0.3)
    a_brevets = alea.random() < 0.6
    a_veille = alea.random() < 0.5
    a_sous_traitance = alea.random() < (0.3 if pme else 0.7)
    a_cii = pme and alea.random() < 0.7
    return {
        "client_id": f"CL{numero:02d}",
        "nom_fictif": f"Client fictif {numero:02d}",
        "secteur": secteur,
        "taille": taille,
        "consultant_id": consultant,
        "pme": pme,
        "dom": numero in CLIENTS_DOM,
        "personnel_chercheurs": personnel,
        "personnel_jeunes_docteurs": arrondi(personnel * alea.uniform(0.05, 0.2)) if a_jeunes_docteurs else 0,
        "dotations_amortissements": arrondi(personnel * alea.uniform(0.1, 0.3)),
        "sous_traitance": arrondi(personnel * alea.uniform(0.1, 0.4)) if a_sous_traitance else 0,
        "sous_traitance_lien_dependance": a_sous_traitance and alea.random() < 0.3,
        "brevets": arrondi(personnel * alea.uniform(0.02, 0.08), 1_000) if a_brevets else 0,
        "veille_technologique": min(60_000, arrondi(personnel * alea.uniform(0.01, 0.05), 1_000)) if a_veille else 0,
        "subventions": arrondi(personnel * alea.uniform(0.0, 0.1)),
        "cii_personnel": arrondi(alea.uniform(50_000, 300_000)) if a_cii else 0,
        "cii_amortissements": arrondi(alea.uniform(0, 50_000)) if a_cii else 0,
        "cii_autres": arrondi(alea.uniform(0, 40_000)) if a_cii else 0,
    }


def generer():
    alea = random.Random(GRAINE)
    return [generer_client(i, *spec, alea) for i, spec in enumerate(COMPOSITION, start=1)]


def ecrire(clients, chemin=SORTIE):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(clients)


if __name__ == "__main__":
    clients = generer()
    ecrire(clients)
    print(f"{len(clients)} clients fictifs écrits dans {SORTIE.relative_to(RACINE)}")
