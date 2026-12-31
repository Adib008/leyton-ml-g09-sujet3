"""
Routage des alertes : envoie chaque changement BOFiP au bon consultant.

Entrees :
  - data/processed/predictions_niveaux.csv : niveau predit par le modele final
    (critique / informatif / bruit) et dispositifs concernes (CIR, CII, CICo, JEI) ;
  - data/fictive/consultants.csv : consultants FICTIFS, dispositifs suivis,
    canal d'alerte et frequence de synthese.

Seules les alertes critiques confirmées donnent une notification simulée.
Les autres restent dans la file de relecture. Le journal des décisions
conserve aussi les mises en attente. Aucun e-mail n'est envoyé.

Utilisation (depuis la racine du depot) :
    python src/routage/router_alertes.py                    # 12 derniers mois
    python src/routage/router_alertes.py --depuis 2026-01-01
Sorties :
    reports/alertes_critiques.csv     une ligne par alerte (changement x consultant)
    reports/syntheses_consultants.csv contenu des syntheses (informatifs)
    reports/routage_resume.md         bilan par consultant
    reports/journal_decisions.jsonl   historique des décisions simulées
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from src.routage.decisions import (IMMEDIATE, RELECTURE, action_pour, charger_avis,  # noqa: E402
                                    avec_decisions)
from src.securite.journal_alertes import JournalAlertes  # noqa: E402

FICHIER_PREDICTIONS = RACINE / "data" / "processed" / "predictions_niveaux.csv"
FICHIER_CONSULTANTS = RACINE / "data" / "fictive" / "consultants.csv"
DOSSIER_REPORTS = RACINE / "reports"
FICHIER_JOURNAL = DOSSIER_REPORTS / "journal_decisions.jsonl"

DISPOSITIFS_LEYTON = {"CIR", "CII", "CICo", "JEI"}
ROLE_VEILLE = "Responsable veille"
SEUIL_PROBA_HAUTE = 0.8


# ---------------------------------------------------------------- lecture
def en_liste(valeur):
    """'CIR;CICo' -> ['CIR', 'CICo'] ; vide ou NaN -> []."""
    if not isinstance(valeur, str) or not valeur.strip():
        return []
    return [morceau.strip() for morceau in valeur.split(";") if morceau.strip()]


def charger_consultants(chemin=FICHIER_CONSULTANTS):
    consultants = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    consultants["dispositifs_suivis"] = consultants["dispositifs_suivis"].apply(en_liste)
    return consultants


def charger_predictions(chemin=FICHIER_PREDICTIONS, depuis=None):
    predictions = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    predictions["dispositifs"] = predictions["dispositifs"].apply(en_liste)
    predictions["proba_critique"] = pd.to_numeric(predictions["proba_critique"]).fillna(0)
    predictions["date_new"] = pd.to_datetime(predictions["date_new"])
    if depuis is None:
        depuis = predictions["date_new"].max() - pd.Timedelta(days=365)
    return predictions[predictions["date_new"] >= pd.Timestamp(depuis)].copy(), pd.Timestamp(depuis)


# ---------------------------------------------------------------- regles
def destinataires(dispositifs, consultants):
    """Consultants qui suivent au moins un des dispositifs ; sinon le responsable veille."""
    if dispositifs:
        masque = consultants["dispositifs_suivis"].apply(lambda suivis: bool(set(suivis) &
                                                                             set(dispositifs)))
    else:
        masque = consultants["role"] == ROLE_VEILLE
    return consultants[masque]


def priorite(changement):
    if changement["niveau_predit"] != "critique":
        return ""
    if changement.get("deuxieme_avis") == "à revoir" and changement.get("niveau_llm"):
        return "basse"
    touche_leyton = bool(set(changement["dispositifs"]) & DISPOSITIFS_LEYTON)
    return "haute" if touche_leyton or changement["proba_critique"] >= SEUIL_PROBA_HAUTE \
        else "normale"


def router(predictions, consultants, avis=None):
    """Retourne une ligne par couple (changement, consultant) a informer."""
    predictions = avec_decisions(predictions, charger_avis() if avis is None else avis)
    lignes = []
    for _, changement in predictions.iterrows():
        action = changement["action"]
        if action == "archive":
            continue
        for _, consultant in destinataires(changement["dispositifs"], consultants).iterrows():
            lignes.append({
                "change_id": changement["change_id"],
                "date": changement["date_new"].date().isoformat(),
                "doc_id": changement["doc_id"],
                "titre": changement["titre"],
                "dispositifs": ";".join(changement["dispositifs"]) or "aucun",
                "niveau": changement["niveau_predit"],
                "priorite": priorite(changement),
                "raison_critique": changement.get("raison_critique", ""),
                "proba_critique": round(float(changement["proba_critique"]), 3),
                "action": action,
                "deuxieme_avis": changement["deuxieme_avis"],
                "niveau_llm": changement["niveau_llm"],
                "consultant_id": consultant["consultant_id"],
                "role": consultant["role"],
                "canal": (consultant["canal_alerte"] if action == IMMEDIATE
                          else "file_de_relecture" if action == RELECTURE
                          else f"synthese_{consultant['frequence_synthese']}"),
                "source_url": changement["source_url"],
            })
    colonnes = ["change_id", "date", "doc_id", "titre", "dispositifs", "niveau", "priorite",
                "raison_critique", "proba_critique", "action", "consultant_id", "role", "canal",
                "source_url", "deuxieme_avis", "niveau_llm"]
    return pd.DataFrame(lignes, columns=colonnes)


# ---------------------------------------------------------------- envoi simule
def evenement(alerte):
    return {"change_id": alerte["change_id"], "niveau": alerte["niveau"],
            "consultant": alerte["consultant_id"], "canal": alerte["canal"],
            "priorite": alerte["priorite"], "source_url": alerte["source_url"],
            "action": alerte["action"], "deuxieme_avis": alerte["deuxieme_avis"],
            "niveau_llm": alerte["niveau_llm"]}


def dernieres_decisions(entrees):
    return {(a["change_id"], a["consultant"]): a for a in
            (e["alerte"] for e in entrees)}


def ecarts_journal(alertes, entrees):
    dernieres = dernieres_decisions(entrees)
    return sum(dernieres.get((a["change_id"], a["consultant_id"])) != evenement(a)
               for a in alertes.to_dict("records") if a["niveau"] == "critique")


def envoyer(alertes, journal):
    """Journaliser les transitions, compter uniquement les notifications simulées."""
    dernieres = {}
    if journal.chemin.exists():
        entrees, erreur = journal.inspecter()
        if erreur:
            raise ValueError(erreur)
        dernieres = dernieres_decisions(entrees)
    nouvelles = 0
    critiques = alertes[alertes["niveau"] == "critique"]
    for _, ligne in critiques.sort_values(["date", "change_id", "consultant_id"]).iterrows():
        cle = (ligne["change_id"], ligne["consultant_id"])
        choix = evenement(ligne)
        if dernieres.get(cle) == choix:
            continue
        if choix["action"] != action_pour("critique", choix["deuxieme_avis"]):
            raise ValueError("Action incohérente avec le deuxième avis")
        journal.ajouter(choix)
        dernieres[cle] = choix
        nouvelles += int(choix["action"] == IMMEDIATE)
    return nouvelles


# ---------------------------------------------------------------- bilan
def bilan_par_consultant(alertes, consultants):
    bilan = consultants[["consultant_id", "role"]].copy()
    bilan["dispositifs_suivis"] = consultants["dispositifs_suivis"].apply(", ".join)
    for nom, masque in [("notifications simulées", alertes["action"] == IMMEDIATE),
                        ("en relecture", alertes["action"] == RELECTURE),
                        ("dont priorité haute", alertes["priorite"] == "haute"),
                        ("informatifs en synthèse", alertes["action"] == "synthese")]:
        compte = alertes[masque].groupby("consultant_id").size()
        bilan[nom] = bilan["consultant_id"].map(compte).fillna(0).astype(int)
    return bilan


def ecrire_resume(predictions, alertes, bilan, depuis):
    niveaux = predictions["niveau_predit"].value_counts()
    sans_dispositif = (predictions["dispositifs"].str.len() == 0).sum()
    texte = [
        "# Routage des alertes – bilan",
        "",
        "Généré par `python src/routage/router_alertes.py`. Consultants **fictifs**, envoi "
        "**simulé**.",
        "",
        f"Période : changements publiés depuis le **{depuis.date().isoformat()}** "
        f"({len(predictions)} changements).",
        "",
        "| Niveau prédit | Changements | Action |",
        "|---|---|---|",
        f"| critique | {niveaux.get('critique', 0)} | confirmation IA ou relecture humaine |",
        f"| informatif | {niveaux.get('informatif', 0)} | synthèse périodique |",
        f"| bruit | {niveaux.get('bruit', 0)} | archivé, rien n'est envoyé |",
        "",
        f"{sans_dispositif} changements ne citent aucun dispositif (règles générales BIC) : "
        "ils vont seulement au responsable de la veille.",
        "",
        "## Charge par consultant",
        "",
        bilan.to_markdown(index=False),
        "",
        f"Notifications simulées sur ce lot : **{(alertes['action'] == IMMEDIATE).sum()}**. "
        f"En attente de relecture : **{(alertes['action'] == RELECTURE).sum()}**.",
        "",
        "Journal des décisions vérifié "
        "(vérification de la chaîne d'empreintes).",
        "",
        "## Lecture",
        "",
        "- Les experts d'un dispositif ne reçoivent que les changements de leur dispositif :",
        "  leur charge reste faible et chaque alerte les concerne.",
        "- Le responsable de la veille reçoit la plus grosse charge, car il filtre aussi les",
        "  règles générales. En production, on pourrait lui envoyer une seule synthèse",
        "  quotidienne au lieu d'une alerte par changement.",
        "",
    ]
    (DOSSIER_REPORTS / "routage_resume.md").write_text("\n".join(texte), encoding="utf-8")


def main():
    parametres = argparse.ArgumentParser(description="Routage des alertes BOFiP")
    parametres.add_argument("--depuis", help="date de début (AAAA-MM-JJ), défaut : 12 mois")
    parametres.add_argument("--journal", default=str(FICHIER_JOURNAL))
    parametres.add_argument("--initialiser", action="store_true",
                            help="Créer le premier journal des décisions si absent.")
    arguments = parametres.parse_args()

    consultants = charger_consultants()
    predictions, depuis = charger_predictions(depuis=arguments.depuis)
    alertes = router(predictions, consultants)

    journal = JournalAlertes(arguments.journal)
    if journal.chemin.resolve() == (DOSSIER_REPORTS / "journal_alertes.jsonl").resolve():
        raise SystemExit("Le journal d’origine est archivé. Choisir un journal de décisions.")
    if not journal.chemin.exists() and journal.chemin.resolve() == FICHIER_JOURNAL.resolve():
        if not arguments.initialiser:
            raise SystemExit("Journal absent. Vérifier la sauvegarde avant toute initialisation.")
    nouvelles = envoyer(alertes, journal)
    entrees, erreur = journal.inspecter()
    if erreur or ecarts_journal(alertes, entrees):
        raise SystemExit(erreur or "Décisions manquantes ou différentes dans le journal")
    alertes[alertes["niveau"] == "critique"].to_csv(
        DOSSIER_REPORTS / "alertes_critiques.csv", index=False, encoding="utf-8-sig")
    alertes[alertes["action"] == "synthese"].to_csv(
        DOSSIER_REPORTS / "syntheses_consultants.csv", index=False, encoding="utf-8-sig")

    bilan = bilan_par_consultant(alertes, consultants)
    ecrire_resume(predictions, alertes, bilan, depuis)
    print(f"{len(predictions)} changements depuis le {depuis.date()} -> "
          f"{(alertes['action'] == 'alerte_immediate').sum()} notifications, "
          f"{(alertes['action'] == 'synthese').sum()} lignes de synthèse, "
          f"{nouvelles} nouvelles notifications simulées")
    print(bilan.to_string(index=False))


if __name__ == "__main__":
    main()
