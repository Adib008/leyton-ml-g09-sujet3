"""
Integrite des donnees : empreintes SHA-256 des fichiers de donnees.

Risque : un fichier de donnees (dataset, annotations) modifie par erreur ou
volontairement fausse l'entrainement et l'evaluation du modele, sans que
personne ne le voie. Le manifeste garde l'empreinte de chaque fichier ;
une seule lettre changee donne une empreinte differente.

Utilisation :
    python src/securite/integrite.py creer     # (re)calcule data/MANIFEST.sha256
    python src/securite/integrite.py verifier  # compare les fichiers au manifeste

Quand on modifie volontairement une donnee, on relance "creer" et on pousse le
manifeste dans le meme commit : le changement est alors visible et trace.
"""
import hashlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_DONNEES = RACINE / "data"
MANIFESTE = DOSSIER_DONNEES / "MANIFEST.sha256"
EXTENSIONS = {".csv", ".parquet", ".json", ".xlsx"}


def empreinte(chemin):
    sha = hashlib.sha256()
    with open(chemin, "rb") as fichier:
        for morceau in iter(lambda: fichier.read(1024 * 1024), b""):
            sha.update(morceau)
    return sha.hexdigest()


def normaliser_csv(chemin):
    """Empreinte d'un CSV independante des fins de ligne (Windows CRLF / Linux LF)."""
    sha = hashlib.sha256()
    with open(chemin, "rb") as fichier:
        sha.update(fichier.read().replace(b"\r\n", b"\n"))
    return sha.hexdigest()


def fichiers_donnees(dossier=DOSSIER_DONNEES):
    return sorted(p for p in dossier.rglob("*")
                  if p.is_file() and p.suffix.lower() in EXTENSIONS
                  and "raw" not in p.relative_to(dossier).parts)


def calculer(dossier=DOSSIER_DONNEES):
    resultat = {}
    for chemin in fichiers_donnees(dossier):
        calcul = normaliser_csv if chemin.suffix.lower() == ".csv" else empreinte
        resultat[chemin.relative_to(dossier).as_posix()] = calcul(chemin)
    return resultat


def ecrire_manifeste(empreintes, manifeste=MANIFESTE):
    lignes = [f"{h}  {nom}" for nom, h in sorted(empreintes.items())]
    manifeste.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def lire_manifeste(manifeste=MANIFESTE):
    resultat = {}
    for ligne in manifeste.read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            h, nom = ligne.split("  ", 1)
            resultat[nom] = h
    return resultat


def comparer(attendu, actuel):
    modifies = sorted(n for n in attendu if n in actuel and attendu[n] != actuel[n])
    manquants = sorted(n for n in attendu if n not in actuel)
    nouveaux = sorted(n for n in actuel if n not in attendu)
    return modifies, manquants, nouveaux


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "verifier"
    if action == "creer":
        empreintes = calculer()
        ecrire_manifeste(empreintes)
        print(f"Manifeste écrit : {len(empreintes)} fichiers -> {MANIFESTE.relative_to(RACINE)}")
        return 0
    if not MANIFESTE.exists():
        print("Pas de manifeste : lancer d'abord « python src/securite/integrite.py creer ».")
        return 1
    modifies, manquants, nouveaux = comparer(lire_manifeste(), calculer())
    for titre, liste in [("Modifiés", modifies), ("Manquants", manquants), ("Nouveaux", nouveaux)]:
        for nom in liste:
            print(f"  {titre} : {nom}")
    if modifies or manquants or nouveaux:
        print("Intégrité NON vérifiée : mettre à jour le manifeste si le changement est voulu.")
        return 1
    print("Intégrité vérifiée : toutes les données correspondent au manifeste.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
