"""
Routage des alertes : envoie chaque changement BOFiP au bon consultant.

Entrees :
  - data/processed/predictions_niveaux.csv : niveau predit par le modele final
    (critique / informatif / bruit) et dispositifs concernes (CIR, CII, CICo, JEI) ;
  - data/fictive/consultants.csv : consultants FICTIFS, dispositifs suivis,
    canal d'alerte et frequence de synthese.

Regles de routage :
  1. Destinataires : les consultants qui suivent au moins un dispositif du
     changement. Un changement sans dispositif (regle generale BIC) va seulement
     au responsable de la veille, qui decide s'il concerne ses collegues.
  2. Niveau :
       - critique   -> alerte immediate, sur le canal du consultant ;
       - informatif -> ajoute a sa synthese (hebdomadaire ou mensuelle) ;
       - bruit      -> archive, rien n'est envoye.
  3. Priorite d'une alerte critique : "haute" si le changement touche un
     dispositif suivi par Leyton (CIR, CII, CICo, JEI) ou si le modele est tres
     sur (proba >= 0.8) ; sinon "normale".
  4. Pas de doublon : une alerte deja enregistree dans le journal (meme
     changement, meme consultant) n'est pas renvoyee.

Aucun e-mail n'est envoye : l'envoi est simule et chaque alerte est enregistree
dans le journal infalsifiable (src/securite/journal_alertes.py).

Utilisation (depuis la racine du depot) :
    python src/routage/router_alertes.py                    # 12 derniers mois
    python src/routage/router_alertes.py --depuis 2026-01-01
Sorties :
    reports/alertes_critiques.csv     une ligne par alerte (changement x consultant)
    reports/syntheses_consultants.csv contenu des syntheses (informatifs)
    reports/routage_resume.md         bilan par consultant
    reports/journal_alertes.jsonl     journal des alertes envoyees
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from src.securite.journal_alertes import JournalAlertes  # noqa: E402

FICHIER_PREDICTIONS = RACINE / "data" / "processed" / "predictions_niveaux.csv"
FICHIER_CONSULTANTS = RACINE / "data" / "fictive" / "consultants.csv"
DOSSIER_REPORTS = RACINE / "reports"
FICHIER_JOURNAL = DOSSIER_REPORTS / "journal_alertes.jsonl"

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


def action_pour(niveau):
    return {"critique": "alerte_immediate", "informatif": "synthese"}.get(niveau, "archive")


def priorite(changement):
    if changement["niveau_predit"] != "critique":
        return ""
    touche_leyton = bool(set(changement["dispositifs"]) & DISPOSITIFS_LEYTON)
    return "haute" if touche_leyton or changement["proba_critique"] >= SEUIL_PROBA_HAUTE \
        else "normale"


def router(predictions, consultants):
    """Retourne une ligne par couple (changement, consultant) a informer."""
    lignes = []
    for _, changement in predictions.iterrows():
        action = action_pour(changement["niveau_predit"])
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
                "consultant_id": consultant["consultant_id"],
                "role": consultant["role"],
                "canal": (consultant["canal_alerte"] if action == "alerte_immediate"
                          else f"synthese_{consultant['frequence_synthese']}"),
                "source_url": changement["source_url"],
            })
    colonnes = ["change_id", "date", "doc_id", "titre", "dispositifs", "niveau", "priorite",
                "raison_critique", "proba_critique", "action", "consultant_id", "role", "canal",
                "source_url"]
    return pd.DataFrame(lignes, columns=colonnes)


# ---------------------------------------------------------------- envoi simule
def envoyer(alertes, journal):
    """Enregistre chaque alerte critique dans le journal, sans doublon.
    Retourne le nombre d'alertes nouvellement envoyees."""
    deja = {(e["alerte"]["change_id"], e["alerte"]["consultant"]) for e in journal.lire()}
    nouvelles = 0
    critiques = alertes[alertes["action"] == "alerte_immediate"]
    for _, alerte in critiques.sort_values(["date", "change_id", "consultant_id"]).iterrows():
        cle = (alerte["change_id"], alerte["consultant_id"])
        if cle in deja:
            continue
        journal.ajouter({"change_id": alerte["change_id"], "niveau": alerte["niveau"],
                         "consultant": alerte["consultant_id"], "canal": alerte["canal"],
                         "priorite": alerte["priorite"], "source_url": alerte["source_url"]})
        deja.add(cle)
        nouvelles += 1
    return nouvelles


# ---------------------------------------------------------------- bilan
def bilan_par_consultant(alertes, consultants):
    bilan = consultants[["consultant_id", "role"]].copy()
    bilan["dispositifs_suivis"] = consultants["dispositifs_suivis"].apply(", ".join)
    for nom, masque in [("alertes critiques", alertes["action"] == "alerte_immediate"),
                        ("dont priorité haute", alertes["priorite"] == "haute"),
                        ("informatifs en synthèse", alertes["action"] == "synthese")]:
        compte = alertes[masque].groupby("consultant_id").size()
        bilan[nom] = bilan["consultant_id"].map(compte).fillna(0).astype(int)
    return bilan


def ecrire_resume(predictions, alertes, bilan, depuis, nouvelles, journal_ok):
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
        f"| critique | {niveaux.get('critique', 0)} | alerte immédiate |",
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
        f"Alertes critiques nouvellement envoyées : **{nouvelles}** "
        "(une alerte déjà dans le journal n'est jamais renvoyée).",
        "",
        f"Journal des alertes : {'intact' if journal_ok else 'ALTÉRÉ'} "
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
    arguments = parametres.parse_args()

    consultants = charger_consultants()
    predictions, depuis = charger_predictions(depuis=arguments.depuis)
    alertes = router(predictions, consultants)

    alertes[alertes["action"] == "alerte_immediate"].to_csv(
        DOSSIER_REPORTS / "alertes_critiques.csv", index=False, encoding="utf-8-sig")
    alertes[alertes["action"] == "synthese"].to_csv(
        DOSSIER_REPORTS / "syntheses_consultants.csv", index=False, encoding="utf-8-sig")

    journal = JournalAlertes(arguments.journal)
    nouvelles = envoyer(alertes, journal)
    journal_ok, erreur = journal.verifier()
    if not journal_ok:
        print(f"ATTENTION : journal altéré ({erreur})")

    bilan = bilan_par_consultant(alertes, consultants)
    ecrire_resume(predictions, alertes, bilan, depuis, nouvelles, journal_ok)
    print(f"{len(predictions)} changements depuis le {depuis.date()} -> "
          f"{(alertes['action'] == 'alerte_immediate').sum()} alertes critiques, "
          f"{(alertes['action'] == 'synthese').sum()} lignes de synthèse, "
          f"{nouvelles} nouvelles alertes dans le journal")
    print(bilan.to_string(index=False))


if __name__ == "__main__":
    main()
