"""
Construit le jeu "or" final (301 changements) avec un niveau fiable par ligne.

Origine du niveau final, par ordre de priorite :
1. audit_methode_b.csv          : 60 lignes annotees a l'aveugle avec la grille
                                  d'impact -> servent de REFERENCE d'evaluation ;
2. reannotation_methode_b.csv   : lignes de confiance basse des regles,
                                  re-annotees avec la meme grille ;
3. reannotation_regles_methode_b.csv : lignes de confiance haute ou moyenne,
                                  re-annotees elles aussi avec la grille
                                  (decembre 2026) ;
4. jeu_or_preannote.csv         : niveau des regles v2, seulement pour une ligne
                                  qui ne serait dans aucun fichier ci-dessus.

Sortie : data/annotation/jeu_or_final.csv

Utilisation :
    python src/annotation/construire_jeu_final.py
"""
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "data" / "annotation"


def main():
    regles = pd.read_csv(DOSSIER / "jeu_or_preannote.csv", dtype=str, keep_default_na=False)
    audit = pd.read_csv(DOSSIER / "audit_methode_b.csv", dtype=str, keep_default_na=False)
    reannot = pd.read_csv(DOSSIER / "reannotation_methode_b.csv", dtype=str, keep_default_na=False)
    chemin_regles = DOSSIER / "reannotation_regles_methode_b.csv"
    reannot_regles = (pd.read_csv(chemin_regles, dtype=str, keep_default_na=False)
                      if chemin_regles.exists() else reannot.iloc[0:0])

    final = regles[["change_id", "groupe", "doc_id", "titre", "date_old", "date_new",
                    "actu_titre", "source_url", "niveau_ia", "confiance", "justification"]].copy()
    final["niveau_final"] = final["niveau_ia"]
    final["origine"] = "regles_v2_confiance_" + final["confiance"]
    final["usage"] = "entrainement"

    for fichier, origine, usage in [(reannot_regles, "grille_reannotation_regles", "entrainement"),
                                    (reannot, "grille_reannotation", "entrainement"),
                                    (audit, "grille_audit_aveugle", "reference")]:
        valeurs = fichier.set_index("change_id")
        masque = final["change_id"].isin(valeurs.index)
        ids = final.loc[masque, "change_id"]
        final.loc[masque, "niveau_final"] = ids.map(valeurs["niveau_methode_b"]).values
        final.loc[masque, "justification"] = ids.map(valeurs["justification_b"]).values
        final.loc[masque, "origine"] = origine
        final.loc[masque, "usage"] = usage

    reste = final["origine"].str.startswith("regles").sum()
    if reste:
        print(f"Attention : {reste} lignes gardent le niveau des règles (non ré-annotées)")

    colonnes = ["change_id", "groupe", "doc_id", "titre", "date_old", "date_new", "actu_titre",
                "niveau_final", "origine", "usage", "justification", "source_url"]
    final = final[colonnes].sort_values(["usage", "groupe", "doc_id", "date_new"])
    final.to_csv(DOSSIER / "jeu_or_final.csv", index=False, encoding="utf-8-sig")

    print(f"{len(final)} lignes -> data/annotation/jeu_or_final.csv\n")
    print(pd.crosstab(final["origine"], final["niveau_final"], margins=True).to_string())
    print()
    print(pd.crosstab([final["usage"], final["groupe"]], final["niveau_final"],
                      margins=True).to_string())


if __name__ == "__main__":
    main()
