"""
Mesurer la fiabilite de la pre-annotation sur l'audit a l'aveugle.

1. Deux membres de l'equipe remplissent data/annotation/audit_aveugle.csv
   (colonnes niveau_annotateur_1 et niveau_annotateur_2), chacun de son cote,
   SANS regarder la pre-annotation.
2. On lance :
       python src/annotation/mesurer_accord.py
3. Le script calcule :
   - l'accord entre les deux humains (kappa de Cohen) ;
   - l'accord entre chaque humain et la pre-annotation ;
   - la matrice de confusion pre-annotation / reponse finale.

Lecture du kappa (Landis et Koch, 1977) :
  0,41-0,60 moyen · 0,61-0,80 bon · 0,81-1,00 presque parfait.
Regle de decision : si le kappa pre-annotation / humains est >= 0,61, la
pre-annotation peut servir d'etiquette d'entrainement ; sinon il faut corriger
la methode et relire plus de lignes.
"""
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

RACINE = Path(__file__).resolve().parents[2]
NIVEAUX = ["critique", "informatif", "bruit"]


def lecture(kappa):
    if kappa > 0.80:
        return "presque parfait"
    if kappa > 0.60:
        return "bon"
    if kappa > 0.40:
        return "moyen"
    if kappa > 0.20:
        return "faible"
    return "très faible"


def nettoyer(serie):
    return serie.fillna("").astype(str).str.strip().str.lower()


def main():
    audit = pd.read_csv(RACINE / "data" / "annotation" / "audit_aveugle.csv", dtype=str)
    preannote = pd.read_csv(RACINE / "data" / "annotation" / "jeu_or_preannote.csv", dtype=str)
    audit = audit.merge(preannote[["change_id", "niveau_ia"]], on="change_id", how="left")

    for colonne in ["niveau_annotateur_1", "niveau_annotateur_2", "niveau_final", "niveau_ia"]:
        audit[colonne] = nettoyer(audit[colonne])

    a1, a2, ia = audit["niveau_annotateur_1"], audit["niveau_annotateur_2"], audit["niveau_ia"]
    deux = audit[a1.isin(NIVEAUX) & a2.isin(NIVEAUX)]
    if deux.empty:
        print("Audit pas encore rempli par les deux annotateurs.")
        return

    print(f"Lignes annotées par les deux : {len(deux)}")
    k = cohen_kappa_score(deux["niveau_annotateur_1"], deux["niveau_annotateur_2"], labels=NIVEAUX)
    print(f"Humain 1 / humain 2 : kappa = {k:.3f} ({lecture(k)})")
    for nom in ["niveau_annotateur_1", "niveau_annotateur_2"]:
        k = cohen_kappa_score(deux[nom], deux["niveau_ia"], labels=NIVEAUX)
        print(f"{nom} / pré-annotation : kappa = {k:.3f} ({lecture(k)})")

    final = audit[audit["niveau_final"].isin(NIVEAUX)]
    if len(final):
        k = cohen_kappa_score(final["niveau_final"], final["niveau_ia"], labels=NIVEAUX)
        print(f"\nRéponse finale / pré-annotation ({len(final)} lignes) : kappa = {k:.3f} ({lecture(k)})")
        matrice = confusion_matrix(final["niveau_final"], final["niveau_ia"], labels=NIVEAUX)
        print("Lignes = réponse finale, colonnes = pré-annotation")
        print(pd.DataFrame(matrice, index=NIVEAUX, columns=NIVEAUX).to_string())


if __name__ == "__main__":
    main()
