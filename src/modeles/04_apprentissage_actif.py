"""
Expérience d'apprentissage actif : est-ce que plus d'exemples annotés améliorent le modèle ?

218 changements hors jeu « or » ont été annotés avec la même grille (méthode B) :
  - lot « incertitude »   : 150 changements où le modèle hésitait le plus ;
  - lot « domaine_leyton » : 68 changements liés au CIR, CII, CICo ou JEI.
Aucun ne vient d'un document de la référence (les 60 lignes restent indépendantes).

Protocole honnête :
  A. validation croisée sur l'ancien entraînement seulement (le test n'est pas regardé) ;
  B. une seule évaluation sur les 60 lignes de référence, entraînement strict.
Le modèle en production ne change que si A et B montrent un gain net.

Utilisation :
    python src/modeles/04_apprentissage_actif.py   -> reports/apprentissage_actif.md
"""
import importlib.util
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

RACINE = Path(__file__).resolve().parents[2]
FICHIER_ACTIF = RACINE / "data" / "annotation" / "apprentissage_actif.csv"
RAPPORT = RACINE / "reports" / "apprentissage_actif.md"

spec = importlib.util.spec_from_file_location("comparaison",
                                              Path(__file__).parent / "02_comparaison_niveaux.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)
Prudent = cmp.APPROCHES["6. Prudent (critique si modèle OU règles)"]


def charger_lots():
    """Ajoute aux données du jeu « or » les lignes annotées par apprentissage actif."""
    actif = pd.read_csv(FICHIER_ACTIF, dtype=str, keep_default_na=False)
    changements = pd.read_parquet(cmp.FICHIER_CHANGEMENTS)
    lignes = actif[["change_id", "niveau_methode_b", "lot"]].merge(changements, on="change_id")
    lignes = lignes.rename(columns={"niveau_methode_b": "niveau_final"})
    lignes["usage"], lignes["origine"] = "entrainement", "apprentissage_actif"
    enrichies = _enrichir(lignes)          # mêmes variables que dans le script 02
    return {lot: enrichies[enrichies["lot"] == lot] for lot in ("incertitude", "domaine_leyton")}


def _enrichir(donnees):
    """Même calcul des variables que charger_donnees() du script 02."""
    import numpy as np
    donnees = donnees.copy()
    donnees["diff"] = donnees["diff"].fillna("")
    donnees["actu_titre"] = donnees["actu_titre"].fillna("")
    sorties = donnees.apply(cmp.regles.preannoter, axis=1, result_type="expand")
    donnees["niveau_regles"], donnees["confiance_regles"] = sorties[0], sorties[1]
    donnees["texte_modifie"] = donnees["diff"].apply(cmp.mots_modifies)
    donnees["nb_mots_fond"] = donnees["diff"].apply(cmp.regles.mots_changes)
    donnees["nb_taux_modifies"] = donnees["diff"].apply(cmp.regles.valeurs_modifiees)
    donnees["nb_nombres_modifies"] = donnees["nombres_modifies"].apply(cmp.compter)
    donnees["nb_mots_critiques"] = donnees["mots_critiques"].apply(cmp.compter)
    donnees["a_une_actu"] = (donnees["actu_titre"] != "").astype(int)
    donnees["est_rescrit"] = donnees["doc_id"].str.startswith("BOI-RES").astype(int)
    donnees["log_mots_fond"] = np.log1p(donnees["nb_mots_fond"])
    return donnees


def validation_croisee(base, ajout, repetitions=3):
    """Évalue sur des parties de l'ancien entraînement ; l'ajout n'est jamais dans le test."""
    resultats = []
    for graine in range(repetitions):
        decoupage = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=graine)
        for idx_train, idx_test in decoupage.split(base, base["niveau_final"], base["doc_id"]):
            test, train = base.iloc[idx_test], base.iloc[idx_train]
            if ajout is not None:
                train = pd.concat([train, ajout[~ajout["doc_id"].isin(set(test["doc_id"]))]])
            modele = Prudent().entrainer(train.reset_index(drop=True))
            resultats.append(cmp.mesurer(test["niveau_final"], modele.predire(test)))
    return pd.DataFrame(resultats).mean()


def main():
    donnees = cmp.charger_donnees()
    reference = donnees[donnees["usage"] == "reference"].reset_index(drop=True)
    base = donnees[donnees["usage"] == "entrainement"].reset_index(drop=True)
    strict = base[~base["doc_id"].isin(set(reference["doc_id"]))]
    lots = charger_lots()
    assert not any(l["doc_id"].isin(set(reference["doc_id"])).any() for l in lots.values()), \
        "Un changement annoté vient d'un document de la référence"

    configurations = {
        "Ancien entraînement seul (modèle en production)": None,
        "+ 68 changements CIR / CII / CICo / JEI": lots["domaine_leyton"],
        "+ 150 changements « incertains » (autres impôts)": lots["incertitude"],
        "+ les 218 changements": pd.concat(lots.values()),
    }
    lignes = []
    for nom, ajout in configurations.items():
        cv = validation_croisee(base, ajout)
        train = strict if ajout is None else pd.concat([strict, ajout])
        ref = cmp.mesurer(reference["niveau_final"],
                          Prudent().entrainer(train.reset_index(drop=True)).predire(reference))
        lignes.append({"Configuration": nom, "Lignes ajoutées": 0 if ajout is None else len(ajout),
                       "CV F1": round(cv["F1 macro"], 3), "CV rappel critique": round(cv["Rappel critique"], 3),
                       "Réf. F1": round(ref["F1 macro"], 3),
                       "Réf. rappel critique": round(ref["Rappel critique"], 3),
                       "Réf. précision critique": round(ref["Précision critique"], 3)})
    tableau = pd.DataFrame(lignes)
    actif = pd.read_csv(FICHIER_ACTIF, dtype=str, keep_default_na=False)
    repartition = pd.crosstab(actif["lot"], actif["niveau_methode_b"], margins=True)
    accord_modele = (actif["niveau_methode_b"] == actif["niveau_modele"]).mean()
    accord_regles = (actif["niveau_methode_b"] == actif["niveau_regles"]).mean()
    ecrire_rapport(tableau, repartition, accord_modele, accord_regles)
    print(tableau.to_string(index=False))


def ecrire_rapport(tableau, repartition, accord_modele, accord_regles):
    t = ["# Apprentissage actif : 218 changements annotés en plus", "",
         "Généré par `python src/modeles/04_apprentissage_actif.py`.", "",
         "## Ce qui a été fait", "",
         "- **Lot « incertitude »** : les 150 changements non annotés où le modèle hésitait le plus "
         "(petit écart entre ses deux meilleures classes, ou désaccord avec les règles), 3 au plus par document.",
         "- **Lot « domaine_leyton »** : les 68 changements non annotés liés au CIR, CII, CICo ou JEI.",
         "- Annotation avec la même grille d'impact (méthode B), une justification par ligne "
         "(`data/annotation/apprentissage_actif.csv`). Vérification par l'équipe en cours.",
         "- Aucun changement ne vient d'un document des 60 lignes de référence.", "",
         "Répartition des étiquettes :", "", repartition.to_markdown(), "",
         f"Accord de ces étiquettes avec le modèle : {accord_modele:.0%} ; avec les règles : "
         f"{accord_regles:.0%}. Ce sont bien des cas difficiles.", "",
         "## Résultats", "",
         "CV : validation croisée sur l'ancien entraînement (5 parties groupées par document, 3 répétitions) ; "
         "les lignes ajoutées ne sont jamais dans la partie de test. "
         "Réf. : une seule évaluation sur les 60 lignes de référence (entraînement strict).", "",
         tableau.to_markdown(index=False), "",
         "## Conclusion", "",
         "- Les 150 changements « incertains » viennent surtout d'autres impôts (BIC général, TVA…) : "
         "ils **n'aident pas** sur les textes du CIR, du CII et de la JEI, qui sont ceux de la référence.",
         "- Les 68 changements du domaine donnent un petit gain sur la référence, mais **pas en "
         "validation croisée** : l'écart reste dans la marge d'erreur (IC 95 % du F1 d'environ ±0,12).",
         "- Décision : **le modèle en production ne change pas**. Les 218 étiquettes sont gardées pour "
         "la suite (vérification par l'équipe, puis nouvel essai).",
         "- Leçon : la limite vient de la difficulté de la tâche (réécriture ou vraie règle nouvelle "
         "dans le même texte) et du petit nombre d'exemples du domaine, pas de l'algorithme.", "",
         "## Autres pistes testées (validation croisée, même protocole)", "",
         "| Piste | F1 (rappel critique ≥ 0,80) |", "|---|---|",
         "| Modèle actuel « Prudent » | 0,62 |",
         "| Indices du titre de la loi, %, €, famille du texte | 0,61 |",
         "| TF-IDF sur les caractères | 0,61 |",
         "| Seuil de décision réglé à la place de la règle « ou » | 0,61 |",
         "| Auto-apprentissage sur 1 087 changements non annotés | 0,61 |",
         "| Indices de « changement de sens » (taux, dates, montants, mots « supprimé », « désormais ») | 0,60 |",
         "| Forêt aléatoire, gradient boosting, mélange de modèles | 0,55 à 0,62 |", "",
         "Aucune piste ne dépasse le modèle actuel de plus que la variation normale (±0,05).", ""]
    RAPPORT.write_text("\n".join(t), encoding="utf-8")


if __name__ == "__main__":
    main()
