"""
Modele final : predit le niveau (critique / informatif / bruit) de TOUS les
changements du dataset, pour le routage des alertes et le tableau de bord.

Approche : "Prudent", retenue dans 02_comparaison_niveaux.py
  - modele enrichi (mots modifies + titre de l'actualite + variables numeriques) ;
  - un changement est critique si le modele OU les regles disent critique.

L'evaluation est deja faite dans 02 (sur les 60 lignes de reference). Ici, le
modele final apprend sur les 301 lignes du jeu "or" (entrainement + reference),
comme on le fait toujours une fois l'approche choisie.

Utilisation (depuis la racine du depot) :
    python src/modeles/03_predire_niveaux.py
Sortie :
    data/processed/predictions_niveaux.csv
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "data" / "processed" / "predictions_niveaux.csv"

spec = importlib.util.spec_from_file_location(
    "comparaison", RACINE / "src" / "modeles" / "02_comparaison_niveaux.py")
comparaison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparaison)


def preparer_tous_les_changements():
    """Memes variables que dans 02, pour les 1 505 changements."""
    regles = comparaison.regles
    donnees = pd.read_parquet(comparaison.FICHIER_CHANGEMENTS)
    donnees["diff"] = donnees["diff"].fillna("")
    donnees["actu_titre"] = donnees["actu_titre"].fillna("")
    sorties = donnees.apply(regles.preannoter, axis=1, result_type="expand")
    donnees["niveau_regles"], donnees["confiance_regles"] = sorties[0], sorties[1]
    donnees["texte_modifie"] = donnees["diff"].apply(comparaison.mots_modifies)
    donnees["nb_mots_fond"] = donnees["diff"].apply(regles.mots_changes)
    donnees["nb_taux_modifies"] = donnees["diff"].apply(regles.valeurs_modifiees)
    donnees["nb_nombres_modifies"] = donnees["nombres_modifies"].apply(comparaison.compter)
    donnees["nb_mots_critiques"] = donnees["mots_critiques"].apply(comparaison.compter)
    donnees["a_une_actu"] = (donnees["actu_titre"] != "").astype(int)
    donnees["est_rescrit"] = donnees["doc_id"].str.startswith("BOI-RES").astype(int)
    donnees["log_mots_fond"] = np.log1p(donnees["nb_mots_fond"])
    return donnees


def main():
    jeu_or = comparaison.charger_donnees()
    modele = comparaison.Prudent().entrainer(jeu_or)

    tous = preparer_tous_les_changements()
    tous["niveau_predit"] = modele.predire(tous)
    probas = modele.classifieur.predict_proba(modele._matrice(tous, False))
    classes = list(modele.classifieur.classes_)
    for niveau in comparaison.NIVEAUX:
        tous[f"proba_{niveau}"] = probas[:, classes.index(niveau)].round(3)
    tous["raison_critique"] = np.where(
        tous["niveau_predit"] != "critique", "",
        np.where(tous["niveau_regles"] == "critique", "règles", "modèle"))

    # Quand le niveau a ete annote (jeu "or"), on le garde a cote pour comparaison
    annote = jeu_or.set_index("change_id")["niveau_final"]
    tous["niveau_annote"] = tous["change_id"].map(annote).fillna("")

    colonnes = ["change_id", "groupe", "doc_id", "titre", "date_old", "date_new", "actu_titre",
                "dispositifs", "niveau_predit", "raison_critique", "proba_critique",
                "proba_informatif", "proba_bruit", "niveau_regles", "niveau_annote",
                "source_url"]
    tous[colonnes].sort_values(["date_new", "doc_id"], ascending=[False, True]).to_csv(
        SORTIE, index=False, encoding="utf-8-sig")

    print(f"{len(tous)} changements -> {SORTIE.relative_to(RACINE)}")
    print(pd.crosstab(tous["groupe"], tous["niveau_predit"], margins=True).to_string())


if __name__ == "__main__":
    main()
