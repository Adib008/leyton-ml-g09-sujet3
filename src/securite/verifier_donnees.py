"""
Verifie qu'aucune donnee personnelle ou secrete n'est presente dans le depot.

Le projet ne doit contenir que des donnees publiques (BOFiP) et des donnees
fictives (consultants). Ce script parcourt les fichiers texte du depot
(csv, md, py, txt, json, yml) et cherche :
- des adresses e-mail personnelles (sont acceptes : domaines d'exemple .test /
  example, et adresses institutionnelles gouv.fr citees dans le BOFiP) ;
- des numeros de telephone francais ou marocains ;
- des IBAN ;
- des cles d'API ou jetons (formats courants) ;
- des mots de passe ecrits en clair (password=..., mot_de_passe=...).

Utilisation :
    python src/securite/verifier_donnees.py          # affiche le rapport
    python src/securite/verifier_donnees.py --strict # code de sortie 1 si probleme (CI)
"""
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
EXTENSIONS = {".html", ".jsonl", ".csv", ".md", ".py", ".txt", ".json", ".yml", ".yaml", ".toml", ".cfg", ".ini"}
DOSSIERS_IGNORES = {".git", ".venv", "venv", "__pycache__", "node_modules", "data/raw"}
TAILLE_MAX = 20 * 1024 * 1024   # au-dela, le fichier est lu par morceaux de lignes

MOTIFS = {
    "email": re.compile(r"\b[\w.+-]+@([\w-]+\.)+[a-z]{2,}\b", re.I),
    "telephone": re.compile(r"(?<![\d.,/])(?:\+33\s?|\+212\s?|0)[5-7]\d(?:[ .-]?\d{2}){4}(?![\d.,/])"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b"),
    "cle_api": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}"
                          r"|AIza[0-9A-Za-z_-]{35}|xox[bp]-[A-Za-z0-9-]{20,})\b"),
    "mot_de_passe": re.compile(r"(?:password|passwd|mot_de_passe|api_key|secret)\s*[:=]\s*"
                               r"['\"][^'\"\s]{6,}['\"]", re.I),
}

# Adresses acceptees :
# - domaines reserves aux exemples (RFC 2606 : .test, example, .invalid) ;
# - boites institutionnelles de l'administration (gouv.fr), citees dans les
#   textes publics du BOFiP (ex. bureaux de la DGFiP pour les consultations).
EMAILS_AUTORISES = re.compile(
    r"@([\w-]+\.)*(test|example\.(com|org|net)|invalid|localhost|gouv\.fr)$", re.I)


def fichiers_a_verifier(racine=RACINE):
    for chemin in racine.rglob("*"):
        relatif = chemin.relative_to(racine).as_posix()
        if any(relatif == d or relatif.startswith(d + "/") or f"/{d}/" in f"/{relatif}"
               for d in DOSSIERS_IGNORES):
            continue
        if chemin.is_file() and chemin.suffix.lower() in EXTENSIONS:
            yield chemin


def verifier_ligne(ligne):
    trouves = []
    for nom, motif in MOTIFS.items():
        for m in motif.finditer(ligne):
            valeur = m.group(0)
            if nom == "email" and EMAILS_AUTORISES.search(valeur):
                continue
            if nom == "iban" and not iban_valide(valeur):
                continue
            trouves.append((nom, valeur))
    return trouves


def iban_valide(texte):
    """Controle modulo 97 : evite les faux positifs (identifiants BOFiP, etc.)."""
    iban = texte.replace(" ", "").upper()
    if not 15 <= len(iban) <= 34:
        return False
    chiffres = "".join(str(int(c, 36)) for c in iban[4:] + iban[:4])
    return int(chiffres) % 97 == 1


def masquer(valeur):
    return valeur[:3] + "***" if len(valeur) > 4 else "***"


def main():
    strict = "--strict" in sys.argv
    problemes = []
    for chemin in fichiers_a_verifier():
        with open(chemin, encoding="utf-8", errors="ignore") as fichier:
            for numero, ligne in enumerate(fichier, start=1):
                for nom, valeur in verifier_ligne(ligne):
                    problemes.append((chemin.relative_to(RACINE).as_posix(), numero, nom,
                                      masquer(valeur)))
    if not problemes:
        print("Aucune donnée personnelle ni secret détecté.")
        return 0
    print(f"{len(problemes)} élément(s) à vérifier :")
    for fichier, numero, nom, valeur in problemes[:200]:
        print(f"  {fichier}:{numero}  [{nom}]  {valeur}")
    return 1 if strict else 0


if __name__ == "__main__":
    sys.exit(main())
