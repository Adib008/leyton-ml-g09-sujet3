"""
Pre-annotation du jeu "or" : niveau critique / informatif / bruit.

Methode (voir docs/methode_annotation.md) :
- Regle d'impact (inspiree de RegTrack, ACL 2026) : un changement est "critique"
  si une entreprise doit changer sa facon d'agir ou de declarer (taux, plafond,
  assiette, condition, duree, date d'effet, obligation, creation ou suppression
  d'un dispositif). "informatif" si la regle reste la meme mais que
  l'administration la precise (rescrit, jurisprudence, exemple, definition).
  "bruit" si seule la forme change (orthographe, renvois, numerotation).
- Etape 1 : regles automatiques (titre de l'actualite + contenu du diff).
- Etape 2 : relecture manuelle des lignes cibles et des lignes de faible
  confiance (colonne relu = oui).

Utilisation :
    python src/annotation/preannoter.py
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]

# --- indices dans le titre / texte de l'actualite
ACTU_LEGALE = re.compile(
    r"loi n°|ordonnance|décret|proroge|prorogation|suppression|supprim|abrog|instaur|création|"
    r"crée|extension|aménagement|taux|actualisation des (montants|plafonds|seuils|barèmes|limites)|"
    r"relèvement|abaissement|exclusion|nouvelle catégorie|mise en conformité|plafonnement|"
    r"entrée en vigueur", re.I)
ACTU_PRECISION = re.compile(
    r"précision|rescrit|jurisprudence|conseil d.état|cour administrative|commentaire|clarification|"
    r"notion|intégration|illustration|modalités d.application|réponse ministérielle", re.I)
ACTU_STRUCTURE = re.compile(
    r"réorganisation|restructuration|renumérotation|refonte|mise à jour des références|"
    r"mise à niveau", re.I)
# L'administration indique elle-meme qu'il n'y a pas de changement de fond
ACTU_SANS_NOUVEAUTE = re.compile(r"sans nouveauté doctrinale", re.I)

# Corrections apres relecture manuelle (change_id -> (niveau, raison))
CORRECTIONS = {
    "BOI-BIC-RICI-10-10-10-10__2024-12-04": (
        "critique", "Relecture : ouverture du CIR aux entreprises au régime de taxation au tonnage "
                    "(changement de champ d'application)"),
}

# --- indices dans le diff
MOIS = "janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre"
CHIFFRE_UNITE = re.compile(
    r"\d+(?:[ .,]\d+)*\s?(?:%|€|euros?|ans|années|mois)|\d{1,2}(?:er)?\s+(?:" + MOIS + r")\s+\d{4}",
    re.I)
VERBE_FORT = re.compile(
    r"abrog|prorog|supprim|instaur|n.est plus|ne sont plus|ne peuvent plus|ne peut plus|"
    r"entre en vigueur|à compter du|sont exclu|est exclu|est porté|sont portés|est ramené|est abaissé",
    re.I)
REFERENCE = re.compile(
    r"BOI-[A-Z0-9-]+|\bcf\.?|\bRES N°|\bn°\s*\d+|\b(titre|chapitre|section|sous-section|division|"
    r"paragraphe|§|art\.|article)\b|\b[IVX]+\b|\d+", re.I)


def normaliser(texte):
    texte = unicodedata.normalize("NFKD", texte or "")
    texte = "".join(c for c in texte if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z]+", " ", texte).strip()


# Avis proceduraux (consultation publique, retrait) : pas un changement de fond
AVIS = re.compile(r"consultation publique|adresser leurs remarques|sont retirés à compter|"
                  r"pour prendre connaissance des nouveaux commentaires|bofip-consultation", re.I)


def lignes(diff, signe):
    return [l[2:] for l in (diff or "").split("\n")
            if l.startswith(signe + " ") and not AVIS.search(l)]


def contient_avis(diff):
    return bool(AVIS.search(diff or ""))


def seulement_forme(diff):
    """Vrai si, une fois retires renvois, numeros et ponctuation, les mots supprimes
    et ajoutes sont les memes (renvoi ou forme seulement)."""
    sup = " ".join(lignes(diff, "-"))
    aj = " ".join(lignes(diff, "+"))
    nettoie = lambda t: sorted(normaliser(REFERENCE.sub(" ", t)).split())
    return nettoie(sup) == nettoie(aj)


def indices_fond(diff):
    zone = " ".join(lignes(diff, "-") + lignes(diff, "+"))
    chiffres_sup = set(CHIFFRE_UNITE.findall(" ".join(lignes(diff, "-"))))
    chiffres_aj = set(CHIFFRE_UNITE.findall(" ".join(lignes(diff, "+"))))
    return {
        "chiffres_modifies": len(chiffres_sup ^ chiffres_aj),
        "verbes_forts": len(VERBE_FORT.findall(zone)),
        "taille": len(zone),
    }


def preannoter(ligne):
    """Retourne (niveau, confiance, regle)."""
    diff = ligne["diff"] or ""
    titre = ligne["actu_titre"] or ""
    texte_actu = (ligne.get("actu_texte") or "")[:600]
    forme = seulement_forme(diff)
    fond = indices_fond(diff)
    a_du_fond = fond["chiffres_modifies"] > 0 or fond["verbes_forts"] > 0

    if not diff.strip():
        return "bruit", "haute", "R1 texte identique"
    if forme and contient_avis(diff):
        return "bruit", "moyenne", "R2b seulement un avis de consultation publique"
    if forme:
        return "bruit", "haute", "R2 renvois ou forme seulement"

    if ligne["label_auto"] == "bruit":
        if a_du_fond:
            return "informatif", "basse", "R3 mise à niveau formelle mais indices de fond"
        if fond["taille"] < 400:
            return "bruit", "moyenne", "R4 mise à niveau formelle, petit changement"
        return "bruit", "basse", "R5 mise à niveau formelle, changement long"

    if ligne["label_auto"] == "incertain":
        if a_du_fond:
            return "critique", "basse", "R6 sans actualité, indices de fond"
        return "informatif", "basse", "R7 sans actualité, pas d'indice de fond"

    # label_auto == important : actualite doctrinale liee
    if ACTU_SANS_NOUVEAUTE.search(titre):
        return "bruit", "haute", "R0 actualité « sans nouveauté doctrinale »"
    if re.search(r"réorganisation structurelle", titre, re.I):
        return "bruit", "moyenne", "R8b réorganisation structurelle (texte déplacé)"
    if ACTU_STRUCTURE.search(titre) and not a_du_fond:
        return "bruit", "moyenne", "R8 réorganisation sans indice de fond"
    legale = bool(ACTU_LEGALE.search(titre) or ACTU_LEGALE.search(texte_actu[:300]))
    precision = bool(ACTU_PRECISION.search(titre))
    if legale and a_du_fond:
        return "critique", "haute", "R9 changement légal + chiffres/verbes forts dans le diff"
    if legale and not a_du_fond:
        return "informatif", "moyenne", "R10 changement légal mais diff sans indice de fond"
    if precision:
        return "informatif", "haute" if not a_du_fond else "moyenne", "R11 précision doctrinale"
    if a_du_fond:
        return "critique", "moyenne", "R12 indices de fond sans signal dans l'actualité"
    return "informatif", "moyenne", "R13 changement doctrinal sans indice de fond"


def main():
    changements = pd.read_parquet(RACINE / "data" / "processed" / "changements.parquet")
    jeu = pd.read_csv(RACINE / "data" / "annotation" / "jeu_or_a_annoter.csv", dtype=str)
    donnees = jeu[["change_id"]].merge(changements, on="change_id", how="left")
    resultats = donnees.apply(
        lambda l: pd.Series(preannoter(l), index=["niveau_ia", "confiance", "regle"]), axis=1)
    donnees = pd.concat([donnees, resultats], axis=1)
    for change_id, (niveau, raison) in CORRECTIONS.items():
        masque = donnees["change_id"] == change_id
        donnees.loc[masque, ["niveau_ia", "confiance", "regle"]] = [niveau, "haute", raison]
    # Les 127 lignes cibles ont ete relues a la main
    donnees["relu"] = (donnees["groupe"] == "cible").map({True: "oui", False: "non"})

    colonnes = ["change_id", "groupe", "doc_id", "titre", "date_old", "date_new", "actu_titre",
                "niveau_ia", "confiance", "regle", "relu", "dispositifs", "diff", "source_url"]
    sortie = donnees[colonnes].rename(columns={"regle": "justification",
                                               "dispositifs": "dispositifs_ia"})
    sortie["niveau_valide"] = ""
    sortie["commentaire"] = ""
    sortie = sortie.sort_values(["groupe", "confiance", "doc_id"])
    sortie.to_csv(RACINE / "data" / "annotation" / "jeu_or_preannote.csv", index=False,
                  encoding="utf-8-sig")

    print(pd.crosstab(donnees["groupe"], donnees["niveau_ia"]).to_string())
    print(donnees["confiance"].value_counts().to_dict())


if __name__ == "__main__":
    main()
