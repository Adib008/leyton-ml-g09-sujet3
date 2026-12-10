"""
Modele de base : classer un changement BOFiP en "important" ou "bruit".

On compare 3 approches, de la plus simple a la plus complete :
  1. Classe majoritaire : repond toujours "important" (reference minimale).
  2. Regle sur la similarite : "bruit" si les deux versions se ressemblent assez.
     Le seuil est choisi sur l'ensemble de validation.
  3. TF-IDF + regression logistique : le modele lit le diff (mots et groupes
     de mots) et utilise aussi la taille du changement.

On ajoute un modele "taille seule" (regression logistique sur les variables
numeriques, sans le texte) pour verifier que le TF-IDF apprend plus que la
longueur du diff.

Trois evaluations :
  A. Decoupage train / validation / test (colonne split), sans document partage.
  B. Transfert : apprendre sur le reste de la serie BIC, tester sur CIR/CII/CICo/JEI.
  C. Validation croisee en 5 parties (groupees par document) : moyenne et ecart-type.

Remarque : depuis 2022 le BOFiP ne publie plus de "mises a niveau formelles".
Tous les exemples "bruit" datent de 2012-2021, d'ou un decoupage non temporel.

Important : les colonnes liees a l'actualite (actu_id, actu_titre, actu_texte,
actu_series, actu_liee_version, origine_label, niveau_suggere) ne sont JAMAIS
utilisees comme entrees : elles contiennent la reponse.

Utilisation (depuis la racine du depot) :
    python src/modeles/01_modele_base.py
Sorties :
    reports/resultats_modele_base.md
    reports/erreurs_modele_base.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (classification_report, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler

RACINE = Path(__file__).resolve().parents[2]
FICHIER_DONNEES = RACINE / "data" / "processed" / "changements.parquet"
DOSSIER_REPORTS = RACINE / "reports"

CLASSES = ["bruit", "important"]
COLONNES_NUMERIQUES = ["similarite", "nb_lignes_supprimees", "nb_lignes_ajoutees",
                       "nb_nombres_modifies", "nb_mots_critiques"]
GRAINE = 42


# ---------------------------------------------------------------- donnees
def charger_donnees():
    donnees = pd.read_parquet(FICHIER_DONNEES)
    # On garde seulement les changements dont l'etiquette est connue
    donnees = donnees[donnees["label_auto"].isin(CLASSES)].copy()
    donnees["diff"] = donnees["diff"].fillna("")
    donnees["y"] = (donnees["label_auto"] == "important").astype(int)
    compter = lambda texte: 0 if not texte else len(str(texte).split(";"))
    donnees["nb_nombres_modifies"] = donnees["nombres_modifies"].apply(compter)
    donnees["nb_mots_critiques"] = donnees["mots_critiques"].apply(compter)
    return donnees


# ---------------------------------------------------------------- modeles
def predire_majoritaire(train, test):
    classe = train["y"].mode()[0]
    return np.full(len(test), classe), np.full(len(test), float(classe))


def choisir_seuil_similarite(donnees):
    """Seuil qui maximise le F1 macro : bruit si similarite >= seuil."""
    meilleur_seuil, meilleur_f1 = 1.0, -1
    for seuil in np.arange(0.50, 1.0001, 0.01):
        prediction = (donnees["similarite"] < seuil).astype(int)
        f1 = f1_score(donnees["y"], prediction, average="macro")
        if f1 > meilleur_f1:
            meilleur_seuil, meilleur_f1 = seuil, f1
    return round(float(meilleur_seuil), 2)


def predire_regle(seuil, test):
    prediction = (test["similarite"] < seuil).astype(int).values
    return prediction, 1 - test["similarite"].values


class ModeleTaille:
    """Regression logistique sur les variables numeriques seulement (pas de texte)."""

    def __init__(self):
        self.normaliseur = StandardScaler()
        self.classifieur = LogisticRegression(class_weight="balanced", max_iter=2000,
                                              random_state=GRAINE)

    def entrainer(self, donnees):
        self.classifieur.fit(self.normaliseur.fit_transform(donnees[COLONNES_NUMERIQUES]),
                             donnees["y"])
        return self

    def predire(self, donnees):
        x = self.normaliseur.transform(donnees[COLONNES_NUMERIQUES])
        return self.classifieur.predict(x), self.classifieur.predict_proba(x)[:, 1]


class ModeleTfidf:
    """TF-IDF sur le diff + variables numeriques, puis regression logistique."""

    def __init__(self):
        self.vectoriseur = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2,
                                           max_features=20000, sublinear_tf=True)
        self.normaliseur = StandardScaler()
        self.classifieur = LogisticRegression(class_weight="balanced", max_iter=2000,
                                              C=1.0, random_state=GRAINE)

    def _matrice(self, donnees, apprendre):
        if apprendre:
            texte = self.vectoriseur.fit_transform(donnees["diff"])
            nombres = self.normaliseur.fit_transform(donnees[COLONNES_NUMERIQUES])
        else:
            texte = self.vectoriseur.transform(donnees["diff"])
            nombres = self.normaliseur.transform(donnees[COLONNES_NUMERIQUES])
        return hstack([texte, csr_matrix(nombres)]).tocsr()

    def entrainer(self, donnees):
        self.classifieur.fit(self._matrice(donnees, True), donnees["y"])
        return self

    def predire(self, donnees):
        matrice = self._matrice(donnees, False)
        return self.classifieur.predict(matrice), self.classifieur.predict_proba(matrice)[:, 1]

    def mots_les_plus_utiles(self, n=15):
        noms = list(self.vectoriseur.get_feature_names_out()) + COLONNES_NUMERIQUES
        poids = self.classifieur.coef_[0]
        ordre = np.argsort(poids)
        return ([(noms[i], round(poids[i], 2)) for i in ordre[:n]],
                [(noms[i], round(poids[i], 2)) for i in ordre[::-1][:n]])


# ---------------------------------------------------------------- evaluation
def mesurer(y_vrai, y_pred):
    return {
        "F1 macro": f1_score(y_vrai, y_pred, average="macro", zero_division=0),
        "Précision important": precision_score(y_vrai, y_pred, pos_label=1, zero_division=0),
        "Rappel important": recall_score(y_vrai, y_pred, pos_label=1, zero_division=0),
        "Précision bruit": precision_score(y_vrai, y_pred, pos_label=0, zero_division=0),
        "Rappel bruit": recall_score(y_vrai, y_pred, pos_label=0, zero_division=0),
    }


def evaluer_protocole(nom, train, validation, test):
    seuil = choisir_seuil_similarite(validation)
    modele = ModeleTfidf().entrainer(train)
    predictions = {
        "Classe majoritaire": predire_majoritaire(train, test),
        f"Règle similarité (seuil {seuil})": predire_regle(seuil, test),
        "Taille du changement seule": ModeleTaille().entrainer(train).predire(test),
        "TF-IDF + régression logistique": modele.predire(test),
    }
    lignes = []
    for methode, (y_pred, _) in predictions.items():
        scores = mesurer(test["y"], y_pred)
        lignes.append({"Méthode": methode, **{k: round(v, 3) for k, v in scores.items()}})
    tableau = pd.DataFrame(lignes)
    y_pred, proba = predictions["TF-IDF + régression logistique"]
    return tableau, modele, y_pred, proba


def validation_croisee(donnees, n_parties=5):
    """F1 macro moyen (et ecart-type) de chaque methode, parties groupees par document."""
    decoupe = StratifiedGroupKFold(n_splits=n_parties, shuffle=True, random_state=GRAINE)
    scores = {"Classe majoritaire": [], "Règle similarité": [],
              "Taille du changement seule": [], "TF-IDF + régression logistique": []}
    for idx_train, idx_test in decoupe.split(donnees, donnees["y"], groups=donnees["doc_id"]):
        train, test = donnees.iloc[idx_train], donnees.iloc[idx_test]
        seuil = choisir_seuil_similarite(train)
        sorties = {
            "Classe majoritaire": predire_majoritaire(train, test)[0],
            "Règle similarité": predire_regle(seuil, test)[0],
            "Taille du changement seule": ModeleTaille().entrainer(train).predire(test)[0],
            "TF-IDF + régression logistique": ModeleTfidf().entrainer(train).predire(test)[0],
        }
        for methode, y_pred in sorties.items():
            scores[methode].append(f1_score(test["y"], y_pred, average="macro"))
    return pd.DataFrame([{"Méthode": m, "F1 macro moyen": round(np.mean(v), 3),
                          "Écart-type": round(np.std(v), 3)} for m, v in scores.items()])


def tableau_markdown(df):
    return df.to_markdown(index=False)


def main():
    donnees = charger_donnees()
    DOSSIER_REPORTS.mkdir(parents=True, exist_ok=True)
    rapport = ["# Résultats du modèle de base (important / bruit)", ""]
    rapport += [f"Données : {len(donnees)} changements étiquetés "
                f"({donnees['y'].sum()} important, {(1 - donnees['y']).sum()} bruit). "
                "Les cas « incertain » sont exclus.", ""]

    # Protocole A : decoupage train / validation / test
    train = donnees[donnees["split"] == "train"]
    validation = donnees[donnees["split"] == "validation"]
    test = donnees[donnees["split"] == "test"]
    tableau_a, modele_a, pred_a, proba_a = evaluer_protocole("A", train, validation, test)
    rapport += ["## A. Découpage train / validation / test (aucun document partagé)", "",
                f"Train : {len(train)} · validation : {len(validation)} · test : {len(test)}", "",
                tableau_markdown(tableau_a), ""]
    matrice = confusion_matrix(test["y"], pred_a, labels=[0, 1])
    rapport += ["Matrice de confusion du modèle TF-IDF sur le test "
                "(lignes = vrai, colonnes = prédit) :", "",
                pd.DataFrame(matrice, index=["vrai bruit", "vrai important"],
                             columns=["prédit bruit", "prédit important"]).to_markdown(), ""]
    test_cible = test[test["groupe"] == "cible"]
    if len(test_cible):
        scores = mesurer(test_cible["y"], pred_a[test["groupe"].values == "cible"])
        rapport += [f"Sur la partie CIR/CII/CICo/JEI du test ({len(test_cible)} changements) : "
                    f"F1 macro = {scores['F1 macro']:.3f}. "
                    "Échantillon très petit : chiffre indicatif seulement.", ""]

    # Protocole B : transfert vers les dispositifs cibles
    entrainement = donnees[donnees["groupe"] == "entrainement"]
    cible = donnees[donnees["groupe"] == "cible"]
    train_b = entrainement[entrainement["split"] != "test"]
    validation_b = entrainement[entrainement["split"] == "test"]
    tableau_b, modele_b, pred_b, proba_b = evaluer_protocole("B", train_b, validation_b, cible)
    rapport += ["## B. Apprendre sur le reste du BIC, tester sur CIR/CII/CICo/JEI", "",
                f"Train : {len(train_b)} · validation : {len(validation_b)} · "
                f"test (cible) : {len(cible)} ({cible['y'].sum()} important, "
                f"{(1 - cible['y']).sum()} bruit)", "",
                tableau_markdown(tableau_b), ""]

    # Validation croisee
    rapport += ["## C. Validation croisée en 5 parties (groupées par document)", "",
                tableau_markdown(validation_croisee(donnees)), ""]

    # Ce que le modele a appris
    vers_bruit, vers_important = modele_a.mots_les_plus_utiles()
    rapport += ["## Ce que le modèle TF-IDF a appris (découpage A)", "",
                "Indices qui poussent vers **bruit** : "
                + ", ".join(f"`{m}`" for m, _ in vers_bruit), "",
                "Indices qui poussent vers **important** : "
                + ", ".join(f"`{m}`" for m, _ in vers_important), ""]

    # Erreurs a analyser
    erreurs = test.assign(prediction=np.where(pred_a == 1, "important", "bruit"),
                          proba_important=proba_a.round(3))
    erreurs = erreurs[erreurs["prediction"] != erreurs["label_auto"]]
    colonnes = ["change_id", "groupe", "label_auto", "prediction", "proba_important",
                "origine_label", "similarite", "actu_titre", "diff", "source_url"]
    erreurs[colonnes].sort_values("proba_important").to_csv(
        DOSSIER_REPORTS / "erreurs_modele_base.csv", index=False, encoding="utf-8-sig")
    rapport += ["## Erreurs", "",
                f"{len(erreurs)} erreurs sur le test du découpage A, listées dans "
                "`reports/erreurs_modele_base.csv` pour l'analyse "
                "(certaines viennent d'étiquettes automatiques fausses).", ""]

    (DOSSIER_REPORTS / "resultats_modele_base.md").write_text("\n".join(rapport), encoding="utf-8")
    print("\n".join(rapport))


if __name__ == "__main__":
    main()
