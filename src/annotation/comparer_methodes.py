"""
Compare les regles de pre-annotation (v1 et v2) a l'annotation independante
"methode B" (grille d'impact professionnelle) sur les 60 lignes de l'audit.

- Lignes 1 a 30 : "dev" (les corrections v2 ont ete concues en regardant
  seulement ces lignes).
- Lignes 31 a 60 : "test" (jamais regardees pour corriger les regles).

Utilisation :
    python src/annotation/comparer_methodes.py
"""
import importlib.util
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

RACINE = Path(__file__).resolve().parents[2]
NIVEAUX = ["critique", "informatif", "bruit"]

spec = importlib.util.spec_from_file_location("preannoter", RACINE / "src/annotation/preannoter.py")
regles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regles)


def lecture_kappa(k):
    if k < 0.21:
        return "faible"
    if k < 0.41:
        return "passable"
    if k < 0.61:
        return "modéré"
    if k < 0.81:
        return "substantiel"
    return "presque parfait"


def main():
    audit = pd.read_csv(RACINE / "data/annotation/audit_methode_b.csv", dtype=str)
    changements = pd.read_parquet(RACINE / "data/processed/changements.parquet")
    d = audit[["ligne_audit", "change_id", "niveau_methode_b"]].merge(
        changements, on="change_id", how="left")
    d["ligne_audit"] = d["ligne_audit"].astype(int)
    d = d.sort_values("ligne_audit")
    v1 = d.apply(regles.preannoter_v1, axis=1, result_type="expand")
    v2 = d.apply(regles.preannoter, axis=1, result_type="expand")
    d["v1"], d["confiance_v1"] = v1[0], v1[1]
    d["v2"], d["regle_v2"] = v2[0], v2[2]

    print("Accord avec la méthode B (kappa de Cohen / accord brut)")
    for nom, s in [("dev (1-30)", d[d.ligne_audit <= 30]), ("test (31-60)", d[d.ligne_audit > 30]),
                   ("total (60)", d)]:
        for version in ["v1", "v2"]:
            k = cohen_kappa_score(s[version], s["niveau_methode_b"])
            acc = (s[version] == s["niveau_methode_b"]).mean()
            print(f"  {nom:13} {version}: kappa={k:.3f} ({lecture_kappa(k)}), accord={acc:.0%}")

    print("\nAccord v1 selon la confiance des règles")
    for c in ["haute", "moyenne", "basse"]:
        s = d[d.confiance_v1 == c]
        print(f"  {c:8} n={len(s):2}  accord={(s.v1 == s.niveau_methode_b).mean():.0%}")

    for version in ["v1", "v2"]:
        print(f"\nMatrice de confusion {version} (lignes = méthode B, colonnes = règles)")
        mat = confusion_matrix(d["niveau_methode_b"], d[version], labels=NIVEAUX)
        print(pd.DataFrame(mat, index=NIVEAUX, columns=NIVEAUX).to_string())

    desaccords = d[d.v2 != d.niveau_methode_b][
        ["ligne_audit", "doc_id", "date_new", "niveau_methode_b", "v1", "v2", "regle_v2"]]
    desaccords.to_csv(RACINE / "reports/desaccords_audit.csv", index=False, encoding="utf-8-sig")
    print(f"\n{len(desaccords)} désaccords restants -> reports/desaccords_audit.csv")


if __name__ == "__main__":
    main()
