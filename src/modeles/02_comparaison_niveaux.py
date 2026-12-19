"""
Comparaison des approches pour classer un changement BOFiP en 3 niveaux :
critique, informatif ou bruit.

Donnees : data/annotation/jeu_or_final.csv (301 changements)
  - usage = "entrainement" (241 lignes) : pour apprendre ;
  - usage = "reference"   (60 lignes)  : annotees a l'aveugle avec la grille
    d'impact, utilisees UNIQUEMENT pour l'evaluation finale.

Approches comparees :
  1. Classe majoritaire          : repond toujours la classe la plus frequente.
  2. Regles v2                   : src/annotation/preannoter.py (aucun apprentissage).
  3. TF-IDF diff + LR            : le modele de base (01) re-entraine en 3 classes.
  4. Modele enrichi              : TF-IDF sur les mots reellement modifies + titre de
                                   l'actualite + variables numeriques, puis LR.
  5. Hybride                     : modele enrichi + la decision des regles comme variable.
  6. Prudent                     : regle metier fixee a l'avance ("ne pas rater un
                                   critique") : critique si le modele enrichi OU les
                                   regles disent critique, sinon l'avis du modele.

Remarque sur le titre de l'actualite : ici il est une ENTREE autorisee. En production,
le copilote voit l'actualite publiee par le BOFiP en meme temps que le changement.
(Dans le modele de base 01, il etait interdit car l'etiquette binaire en etait tiree.)

Deux evaluations :
  A. Validation croisee (5 parties, groupees par document) sur l'entrainement :
     sert a comparer les approches sans toucher a la reference.
  B. Evaluation finale sur les 60 lignes de reference, avec deux entrainements :
     - "complet"      : les 241 lignes d'entrainement ;
     - "strict"       : sans les documents presents dans la reference (aucune
                        autre version du meme document n'est vue a l'entrainement).
     Intervalle de confiance a 95 % du F1 macro par bootstrap (1000 tirages).

Metrique la plus importante pour Leyton : le RAPPEL des changements critiques
(un changement critique rate = un client mal conseille).

Utilisation (depuis la racine du depot) :
    python src/modeles/02_comparaison_niveaux.py
Sorties :
    reports/resultats_comparaison_niveaux.md
    reports/erreurs_comparaison_niveaux.csv
"""
import importlib.util
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, cohen_kappa_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler

RACINE = Path(__file__).resolve().parents[2]
FICHIER_CHANGEMENTS = RACINE / "data" / "processed" / "changements.parquet"
FICHIER_OR = RACINE / "data" / "annotation" / "jeu_or_final.csv"
DOSSIER_REPORTS = RACINE / "reports"

NIVEAUX = ["critique", "informatif", "bruit"]
GRAINE = 42
RAPPEL_CRITIQUE_MIN = 0.80   # exigence metier : rater au plus 1 critique sur 5

spec = importlib.util.spec_from_file_location("preannoter",
                                              RACINE / "src" / "annotation" / "preannoter.py")
regles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regles)


# ---------------------------------------------------------------- donnees
def mots_modifies(diff):
    """Texte des seuls mots ajoutes (prefixe a_) et supprimes (prefixe s_)."""
    import difflib
    avant = regles.normaliser(" ".join(regles.lignes(diff, "-"))).split()
    apres = regles.normaliser(" ".join(regles.lignes(diff, "+"))).split()
    morceaux = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, avant, apres,
                                                      autojunk=False).get_opcodes():
        if op == "equal":
            continue
        morceaux += ["s_" + m for m in avant[i1:i2]] + ["a_" + m for m in apres[j1:j2]]
    return " ".join(morceaux)


def compter(texte):
    return 0 if not texte else len(str(texte).split(";"))


def charger_donnees():
    gold = pd.read_csv(FICHIER_OR, dtype=str, keep_default_na=False)
    changements = pd.read_parquet(FICHIER_CHANGEMENTS)
    donnees = gold[["change_id", "niveau_final", "usage", "origine"]].merge(
        changements, on="change_id", how="left")
    donnees["diff"] = donnees["diff"].fillna("")
    donnees["actu_titre"] = donnees["actu_titre"].fillna("")

    sorties = donnees.apply(regles.preannoter, axis=1, result_type="expand")
    donnees["niveau_regles"], donnees["confiance_regles"] = sorties[0], sorties[1]

    donnees["texte_modifie"] = donnees["diff"].apply(mots_modifies)
    donnees["nb_mots_fond"] = donnees["diff"].apply(regles.mots_changes)
    donnees["nb_taux_modifies"] = donnees["diff"].apply(regles.valeurs_modifiees)
    donnees["nb_nombres_modifies"] = donnees["nombres_modifies"].apply(compter)
    donnees["nb_mots_critiques"] = donnees["mots_critiques"].apply(compter)
    donnees["a_une_actu"] = (donnees["actu_titre"] != "").astype(int)
    donnees["est_rescrit"] = donnees["doc_id"].str.startswith("BOI-RES").astype(int)
    donnees["log_mots_fond"] = np.log1p(donnees["nb_mots_fond"])
    return donnees


COLONNES_NUMERIQUES = ["similarite", "nb_lignes_supprimees", "nb_lignes_ajoutees",
                       "nb_nombres_modifies", "nb_mots_critiques", "log_mots_fond",
                       "nb_taux_modifies", "a_une_actu", "est_rescrit"]


# ---------------------------------------------------------------- modeles
class Majoritaire:
    def entrainer(self, donnees):
        self.classe = donnees["niveau_final"].mode()[0]
        return self

    def predire(self, donnees):
        return np.full(len(donnees), self.classe)


class Regles:
    def entrainer(self, donnees):
        return self

    def predire(self, donnees):
        return donnees["niveau_regles"].values


class TfidfDiff:
    """Modele de base : TF-IDF (1-2 grammes) sur tout le diff + LR."""

    def __init__(self):
        self.vectoriseur = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000,
                                           sublinear_tf=True)
        self.classifieur = LogisticRegression(class_weight="balanced", max_iter=3000,
                                              random_state=GRAINE)

    def entrainer(self, donnees):
        self.classifieur.fit(self.vectoriseur.fit_transform(donnees["diff"]),
                             donnees["niveau_final"])
        return self

    def predire(self, donnees):
        return self.classifieur.predict(self.vectoriseur.transform(donnees["diff"]))


class Enrichi:
    """TF-IDF sur les mots modifies + titre de l'actualite + variables numeriques."""

    avec_regles = False

    def __init__(self, C=1.0):
        self.vect_modifie = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                            token_pattern=r"(?u)\b\w[\w']+\b")
        self.vect_actu = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        self.normaliseur = StandardScaler()
        self.classifieur = LogisticRegression(class_weight="balanced", max_iter=3000, C=C,
                                              random_state=GRAINE)

    def _variables_regles(self, donnees):
        if not self.avec_regles:
            return np.zeros((len(donnees), 0))
        return np.column_stack([(donnees["niveau_regles"] == n).astype(float)
                                for n in NIVEAUX])

    def _matrice(self, donnees, apprendre):
        if apprendre:
            a = self.vect_modifie.fit_transform(donnees["texte_modifie"])
            b = self.vect_actu.fit_transform(donnees["actu_titre"])
            c = self.normaliseur.fit_transform(donnees[COLONNES_NUMERIQUES])
        else:
            a = self.vect_modifie.transform(donnees["texte_modifie"])
            b = self.vect_actu.transform(donnees["actu_titre"])
            c = self.normaliseur.transform(donnees[COLONNES_NUMERIQUES])
        return hstack([a, b, csr_matrix(c), csr_matrix(self._variables_regles(donnees))]).tocsr()

    def entrainer(self, donnees):
        self.classifieur.fit(self._matrice(donnees, True), donnees["niveau_final"])
        return self

    def predire(self, donnees):
        return self.classifieur.predict(self._matrice(donnees, False))

    def variables_les_plus_utiles(self, niveau, n=12):
        noms = (["mot:" + m for m in self.vect_modifie.get_feature_names_out()]
                + ["actu:" + m for m in self.vect_actu.get_feature_names_out()]
                + COLONNES_NUMERIQUES
                + (["regles=" + n for n in NIVEAUX] if self.avec_regles else []))
        poids = self.classifieur.coef_[list(self.classifieur.classes_).index(niveau)]
        ordre = np.argsort(poids)[::-1][:n]
        return [(noms[i], round(float(poids[i]), 2)) for i in ordre]


class Hybride(Enrichi):
    avec_regles = True


class Prudent(Enrichi):
    """Regle metier fixee AVANT l'evaluation : ne pas rater un changement critique.
    Critique si le modele enrichi OU les regles disent critique ; sinon, avis du modele."""

    def predire(self, donnees):
        prediction = super().predire(donnees)
        return np.where(donnees["niveau_regles"].values == "critique", "critique", prediction)


APPROCHES = {
    "1. Classe majoritaire": Majoritaire,
    "2. Règles v2": Regles,
    "3. TF-IDF diff + LR": TfidfDiff,
    "4. Modèle enrichi": Enrichi,
    "5. Hybride (enrichi + règles)": Hybride,
    "6. Prudent (critique si modèle OU règles)": Prudent,
}


# ---------------------------------------------------------------- evaluation
def mesurer(y_vrai, y_pred):
    return {
        "F1 macro": f1_score(y_vrai, y_pred, average="macro", labels=NIVEAUX, zero_division=0),
        "Kappa": cohen_kappa_score(y_vrai, y_pred),
        "Exactitude": accuracy_score(y_vrai, y_pred),
        "Rappel critique": recall_score(y_vrai, y_pred, labels=["critique"], average="macro",
                                        zero_division=0),
        "Précision critique": precision_score(y_vrai, y_pred, labels=["critique"],
                                              average="macro", zero_division=0),
    }


def intervalle_bootstrap(y_vrai, y_pred, n=1000):
    rng = np.random.default_rng(GRAINE)
    y_vrai, y_pred = np.asarray(y_vrai), np.asarray(y_pred)
    scores = []
    for _ in range(n):
        idx = rng.integers(0, len(y_vrai), len(y_vrai))
        scores.append(f1_score(y_vrai[idx], y_pred[idx], average="macro", labels=NIVEAUX,
                               zero_division=0))
    return np.percentile(scores, [2.5, 97.5])


def validation_croisee(entrainement):
    decoupage = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=GRAINE)
    resultats = {nom: [] for nom in APPROCHES}
    for idx_train, idx_test in decoupage.split(entrainement, entrainement["niveau_final"],
                                               entrainement["doc_id"]):
        train, test = entrainement.iloc[idx_train], entrainement.iloc[idx_test]
        for nom, Classe in APPROCHES.items():
            prediction = Classe().entrainer(train).predire(test)
            resultats[nom].append(mesurer(test["niveau_final"], prediction))
    lignes = []
    for nom, mesures in resultats.items():
        tableau = pd.DataFrame(mesures)
        ligne = {"Approche": nom}
        for colonne in ["F1 macro", "Kappa", "Rappel critique"]:
            ligne[colonne] = f"{tableau[colonne].mean():.3f} ± {tableau[colonne].std():.3f}"
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def evaluation_finale(entrainement, reference, nom_entrainement):
    lignes, predictions = [], {}
    for nom, Classe in APPROCHES.items():
        modele = Classe().entrainer(entrainement)
        prediction = modele.predire(reference)
        predictions[nom] = prediction
        mesures = mesurer(reference["niveau_final"], prediction)
        bas, haut = intervalle_bootstrap(reference["niveau_final"], prediction)
        ligne = {"Approche": nom, "Entraînement": f"{nom_entrainement} ({len(entrainement)})"}
        ligne.update({k: round(v, 3) for k, v in mesures.items()})
        ligne["IC 95 % F1"] = f"[{bas:.2f} ; {haut:.2f}]"
        lignes.append(ligne)
    return pd.DataFrame(lignes), predictions


def matrice(y_vrai, y_pred):
    return pd.DataFrame(confusion_matrix(y_vrai, y_pred, labels=NIVEAUX),
                        index=[f"vrai {n}" for n in NIVEAUX],
                        columns=[f"prédit {n}" for n in NIVEAUX])


def main():
    donnees = charger_donnees()
    entrainement = donnees[donnees["usage"] == "entrainement"].reset_index(drop=True)
    reference = donnees[donnees["usage"] == "reference"].reset_index(drop=True)
    docs_reference = set(reference["doc_id"])
    strict = entrainement[~entrainement["doc_id"].isin(docs_reference)].reset_index(drop=True)

    print(f"Entraînement : {len(entrainement)} lignes ({len(strict)} sans document de la "
          f"référence) ; référence : {len(reference)} lignes")

    cv = validation_croisee(entrainement)
    print("\nA. Validation croisée (entraînement, 5 parties groupées par document)")
    print(cv.to_string(index=False))

    final_complet, pred_complet = evaluation_finale(entrainement, reference, "complet")
    final_strict, pred_strict = evaluation_finale(strict, reference, "strict")
    final = pd.concat([final_complet, final_strict], ignore_index=True)
    print("\nB. Évaluation finale sur les 60 lignes de référence")
    print(final.to_string(index=False))

    # Critere metier fixe a l'avance : rappel critique >= 0.80 (on ne doit pas rater
    # les changements critiques), puis le meilleur F1 macro, en entrainement strict.
    candidats = final_strict[final_strict["Rappel critique"] >= RAPPEL_CRITIQUE_MIN]
    meilleur = candidats.sort_values(["F1 macro", "Kappa"], ascending=False).iloc[0]["Approche"]
    print(f"\nApproche retenue (rappel critique >= {RAPPEL_CRITIQUE_MIN}, puis F1) : {meilleur}")
    mat_meilleur = matrice(reference["niveau_final"], pred_strict[meilleur])
    mat_regles = matrice(reference["niveau_final"], pred_strict["2. Règles v2"])

    erreurs = reference[["change_id", "doc_id", "date_new", "actu_titre", "niveau_final"]].copy()
    erreurs["regles_v2"] = pred_strict["2. Règles v2"]
    erreurs["modele_retenu"] = pred_strict[meilleur]
    erreurs = erreurs[erreurs["modele_retenu"] != erreurs["niveau_final"]]
    erreurs.to_csv(DOSSIER_REPORTS / "erreurs_comparaison_niveaux.csv", index=False,
                   encoding="utf-8-sig")

    modele_enrichi = Enrichi().entrainer(entrainement)
    utiles = {n: modele_enrichi.variables_les_plus_utiles(n) for n in NIVEAUX}
    ecrire_rapport(len(entrainement), len(strict), len(reference), len(docs_reference),
                   cv, final, meilleur, mat_meilleur, mat_regles, utiles, len(erreurs),
                   entrainement["origine"].value_counts().to_dict())
    print("Rapport : reports/resultats_comparaison_niveaux.md")


def ecrire_rapport(n_train, n_strict, n_ref, n_docs_ref, cv, final, meilleur, mat_meilleur,
                   mat_regles, utiles, n_erreurs, origines_entrainement):
    strict = final[final["Entraînement"].str.startswith("strict")].set_index("Approche")
    cv_regles = cv.set_index("Approche").loc["2. Règles v2", "F1 macro"].split(" ")[0]
    f1_regles_ref = strict.loc["2. Règles v2", "F1 macro"]
    f1_enrichi = strict.loc["4. Modèle enrichi", "F1 macro"]
    f1_tfidf = strict.loc["3. TF-IDF diff + LR", "F1 macro"]
    vp_critique = int(mat_meilleur.loc["vrai critique", "prédit critique"])
    n_critique = int(mat_meilleur.loc["vrai critique"].sum())
    faux_critique = int(mat_meilleur["prédit critique"].sum()) - vp_critique
    origines = ", ".join(f"{o} ({n})" for o, n in origines_entrainement.items())
    texte = [
        "# Comparaison des approches : critique / informatif / bruit",
        "",
        "Généré par `python src/modeles/02_comparaison_niveaux.py`.",
        "",
        "## Données",
        "",
        f"- Entraînement : {n_train} lignes du jeu « or » final "
        f"({n_strict} sans aucun document présent dans la référence).",
        f"- Référence : {n_ref} lignes annotées à l'aveugle avec la grille d'impact "
        f"({n_docs_ref} documents), jamais utilisées pour apprendre.",
        "",
        "## A. Validation croisée sur l'entraînement (moyenne ± écart-type)",
        "",
        cv.to_markdown(index=False),
        "",
        f"Origine des étiquettes d'entraînement : {origines}.",
        "Si des lignes portent le niveau des règles, celles-ci sont avantagées dans cette",
        "validation croisée : seule l'évaluation B est juste pour elles.",
        "",
        "## B. Évaluation finale sur les 60 lignes de référence",
        "",
        final.to_markdown(index=False),
        "",
        "« strict » : aucune autre version d'un document de la référence n'est vue à",
        "l'entraînement. C'est l'évaluation la plus honnête.",
        "",
        "Critère de choix fixé à l'avance : un rappel critique d'au moins "
        f"{RAPPEL_CRITIQUE_MIN:.0%} (exigence métier), puis le meilleur F1 macro, en",
        "entraînement strict.",
        "",
        f"**Approche retenue : {meilleur}**",
        "",
        "### Matrice de confusion – approche retenue (strict)",
        "",
        mat_meilleur.to_markdown(),
        "",
        "### Matrice de confusion – règles v2",
        "",
        mat_regles.to_markdown(),
        "",
        "## Ce que le modèle enrichi a appris (variables au poids le plus fort)",
        "",
    ]
    for niveau, liste in utiles.items():
        texte.append(f"- **{niveau}** : " + ", ".join(f"`{n}` ({p})" for n, p in liste))
    texte += [
        "",
        f"Les {n_erreurs} erreurs de l'approche retenue sont dans "
        "`reports/erreurs_comparaison_niveaux.csv`.",
        "",
        "## Lecture des résultats",
        "",
        f"1. **Règles : validation croisée {cv_regles}, référence {f1_regles_ref:.2f}.** "
        "Avec la première version du jeu « or »",
        "   (193 lignes au niveau des règles), la validation croisée donnait 0,87 aux règles :",
        "   elle les surestimait. Depuis la ré-annotation avec la grille, les deux mesures",
        "   concordent, ce qui confirme que le bruit d'étiquettes faussait la validation croisée.",
        f"2. **Le modèle enrichi bat le modèle de base** (F1 strict {f1_enrichi:.2f} contre "
        f"{f1_tfidf:.2f}) :",
        "   regarder seulement les mots réellement modifiés et le titre de l'actualité aide",
        "   beaucoup plus que lire tout le diff.",
        f"3. **L'approche retenue attrape {vp_critique} changements critiques sur "
        f"{n_critique}**, mais",
        f"   classe aussi {faux_critique} changements non critiques en « critique » "
        "(fausses alertes).",
        "   Pour Leyton, une fausse alerte coûte quelques minutes de lecture à un consultant ;",
        "   un critique raté peut coûter un redressement fiscal à un client.",
        "4. **Confusion principale : informatif / critique.** C'est la frontière la plus fine",
        "   (une précision de la doctrine ou une vraie nouvelle règle ?). C'est là qu'un LLM",
        "   guidé par la grille d'impact peut apporter le plus (prochaine étape).",
        "",
        "## Limites",
        "",
        "- 60 lignes de référence : les intervalles de confiance sont larges ; une différence",
        "  de quelques points de F1 entre deux approches n'est pas significative.",
        "- Toutes les étiquettes viennent de la grille d'impact appliquée par l'assistant IA du",
        "  groupe, pas d'un expert fiscal : une validation humaine reste souhaitable.",
        "",
    ]
    (DOSSIER_REPORTS / "resultats_comparaison_niveaux.md").write_text("\n".join(texte),
                                                                       encoding="utf-8")


if __name__ == "__main__":
    main()
