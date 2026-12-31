"""
Resume periodique pour chaque consultant (hebdomadaire ou mensuel).

Pour chaque consultant FICTIF, le resume liste les changements de ses
dispositifs publies pendant la periode :
  1. d'abord les changements CRITIQUES (confirmes ou en relecture,
     rappeles ici pour avoir une vue complete) ;
  2. puis les changements INFORMATIFS (envoyes seulement dans ce resume).
Le bruit n'apparait pas.

Pour chaque changement, le resume donne une phrase "Ce qui change", extraite
automatiquement du texte ajoute dans la nouvelle version (resume extractif :
on recopie la phrase la plus importante, on n'invente rien).

Periode :
  - frequence "hebdomadaire" -> les 7 jours qui finissent a la date --fin ;
  - frequence "mensuelle"    -> les 30 jours qui finissent a la date --fin.
Par defaut, --fin est la date du changement le plus recent.

Utilisation (depuis la racine du depot) :
    python src/routage/resume_hebdomadaire.py
    python src/routage/resume_hebdomadaire.py --fin 2026-08-09
Sorties :
    reports/resumes/resume_<consultant>.md   un resume par consultant
    reports/resumes/index.md                 tableau de tous les resumes
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from src.routage.decisions import avec_decisions, charger_avis  # noqa: E402
from src.routage.router_alertes import (FICHIER_PREDICTIONS, charger_consultants,  # noqa: E402
                                        destinataires, en_liste, priorite)

FICHIER_CHANGEMENTS = RACINE / "data" / "processed" / "changements.parquet"
DOSSIER_RESUMES = RACINE / "reports" / "resumes"
JOURS_PAR_FREQUENCE = {"hebdomadaire": 7, "mensuelle": 30}
LONGUEUR_PHRASE_MAX = 280

# Indices qu'une phrase porte une regle (taux, montant, date, obligation...)
INDICES_IMPORTANTS = re.compile(
    r"\d+(?:[.,]\d+)?\s?%|\d[\d\s]*\s?(?:€|euros?)|\b(?:19|20)\d{2}\b|"
    r"\b(?:taux|plafond|seuil|montant|durée|délai|condition|obligation|"
    r"exonér|déductib|éligib|supprim|abrog|prorog|instaur|cré[ée]|"
    r"doit|doivent|ne peu[tv]|ne sont pas|exclu)", re.I)
RENVOI = re.compile(r"^\s*(?:\(?\s*cf\.|voir|\d+\s*$|[IVX]+\.\s|[A-Z]\.\s)"
                    r"|\((?:sous-)?(?:section|chapitre|titre)\b[^)]*BOI-", re.I)


# ---------------------------------------------------------------- extraction
def lignes_du_diff(diff, signe):
    return [ligne[2:].strip() for ligne in str(diff or "").split("\n")
            if ligne.startswith(signe + " ") and len(ligne) > 2]


def couper(phrase, longueur=LONGUEUR_PHRASE_MAX):
    phrase = re.sub(r"\s+", " ", phrase).strip()
    if len(phrase) <= longueur:
        return phrase
    return phrase[:longueur].rsplit(" ", 1)[0] + " […]"


def phrase_cle(diff):
    """Phrase ajoutee la plus importante ; sinon, phrase supprimee la plus importante."""
    for signe, prefixe in (("+", ""), ("-", "Passage supprimé : ")):
        candidates = [l for l in lignes_du_diff(diff, signe)
                      if len(l) >= 40 and not RENVOI.search(l)]
        if candidates:
            meilleure = max(candidates,
                            key=lambda l: (len(INDICES_IMPORTANTS.findall(l)), len(l)))
            return prefixe + couper(meilleure)
    return "Changement de forme uniquement (renvois, présentation)."


# ---------------------------------------------------------------- donnees
def charger(fin=None):
    predictions = pd.read_csv(FICHIER_PREDICTIONS, dtype=str, keep_default_na=False)
    predictions["dispositifs"] = predictions["dispositifs"].apply(en_liste)
    predictions["proba_critique"] = pd.to_numeric(predictions["proba_critique"]).fillna(0)
    predictions["date_new"] = pd.to_datetime(predictions["date_new"])
    diffs = pd.read_parquet(FICHIER_CHANGEMENTS, columns=["change_id", "diff"])
    predictions = predictions.merge(diffs, on="change_id", how="left")
    fin = pd.Timestamp(fin) if fin else predictions["date_new"].max()
    return avec_decisions(predictions, charger_avis()), fin


def changements_du_consultant(predictions, consultant, consultants, fin):
    jours = JOURS_PAR_FREQUENCE.get(consultant["frequence_synthese"], 7)
    debut = fin - pd.Timedelta(days=jours - 1)
    periode = predictions[(predictions["date_new"] >= debut) & (predictions["date_new"] <= fin)
                          & predictions["niveau_predit"].isin(["critique", "informatif"])]
    garder = periode.apply(lambda c: consultant["consultant_id"] in set(
        destinataires(c["dispositifs"], consultants)["consultant_id"]), axis=1)
    choisis = periode[garder] if len(periode) else periode
    ordre = {"critique": 0, "informatif": 1}
    choisis = choisis.assign(_ordre=choisis["niveau_predit"].map(ordre))
    return choisis.sort_values(["_ordre", "date_new"], ascending=[True, False]), debut


# ---------------------------------------------------------------- ecriture
def bloc_changement(c):
    dispositifs = ", ".join(c["dispositifs"]) or "aucun (règle générale)"
    entete = f"#### {c['titre']}"
    infos = (f"- **Document** : `{c['doc_id']}` – version du {c['date_new'].date()}\n"
             f"- **Dispositifs** : {dispositifs}")
    if c["niveau_predit"] == "critique":
        statut = "notification simulée" if c["action"] == "alerte_immediate" else "en relecture"
        infos += f"\n- **Priorité** : {priorite(c)} · {statut}"
    infos += (f"\n- **Ce qui change** : {phrase_cle(c['diff'])}"
              f"\n- **Source** : {c['source_url']}")
    return f"{entete}\n\n{infos}\n"


def ecrire_resume(consultant, changements, debut, fin):
    critiques = changements[changements["niveau_predit"] == "critique"]
    informatifs = changements[changements["niveau_predit"] == "informatif"]
    lignes = [
        f"# Résumé {consultant['frequence_synthese']} – {consultant['consultant_id']} "
        f"({consultant['role']})",
        "",
        f"Période : du {debut.date()} au {fin.date()} · Dispositifs suivis : "
        f"{', '.join(consultant['dispositifs_suivis'])}",
        "",
        f"**{len(critiques)} changement(s) critique(s)** · "
        f"**{len(informatifs)} changement(s) informatif(s)**",
        "",
    ]
    if changements.empty:
        lignes.append("Aucun changement important sur vos dispositifs pendant cette période.")
    if len(critiques):
        lignes += ["## Changements critiques", ""]
        lignes += [bloc_changement(c) for _, c in critiques.iterrows()]
    if len(informatifs):
        lignes += ["## Changements informatifs", ""]
        lignes += [bloc_changement(c) for _, c in informatifs.iterrows()]
    lignes += ["", "---", "Résumé généré automatiquement (consultant fictif, envoi simulé). "
               "« Ce qui change » est une phrase recopiée du BOFiP : se référer à la source."]
    chemin = DOSSIER_RESUMES / f"resume_{consultant['consultant_id']}.md"
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return len(critiques), len(informatifs)


def main():
    parametres = argparse.ArgumentParser(description="Résumés périodiques par consultant")
    parametres.add_argument("--fin", help="dernier jour de la période (AAAA-MM-JJ)")
    arguments = parametres.parse_args()

    predictions, fin = charger(arguments.fin)
    consultants = charger_consultants()
    DOSSIER_RESUMES.mkdir(parents=True, exist_ok=True)

    index = []
    for _, consultant in consultants.iterrows():
        changements, debut = changements_du_consultant(predictions, consultant, consultants, fin)
        nb_critiques, nb_informatifs = ecrire_resume(consultant, changements, debut, fin)
        index.append({"Consultant": consultant["consultant_id"], "Rôle": consultant["role"],
                      "Fréquence": consultant["frequence_synthese"],
                      "Période": f"{debut.date()} → {fin.date()}",
                      "Critiques": nb_critiques, "Informatifs": nb_informatifs,
                      "Fichier": f"[resume_{consultant['consultant_id']}.md]"
                                 f"(resume_{consultant['consultant_id']}.md)"})
    tableau = pd.DataFrame(index)
    (DOSSIER_RESUMES / "index.md").write_text(
        "# Résumés périodiques des consultants\n\n"
        f"Générés par `python src/routage/resume_hebdomadaire.py` (fin de période : "
        f"{fin.date()}).\n\n" + tableau.to_markdown(index=False) + "\n", encoding="utf-8")
    print(tableau.drop(columns="Fichier").to_string(index=False))


if __name__ == "__main__":
    main()
