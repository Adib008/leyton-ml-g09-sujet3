"""
Lien entre la veille et le simulateur : chaque alerte critique reçoit son impact en euros.

Idée : une alerte compare deux versions d'un texte du BOFiP (date_old -> date_new).
Si les règles du simulateur ne sont pas les mêmes à ces deux dates, on calcule le
crédit de chaque client du portefeuille avec les règles de chaque date. L'écart
donne l'impact chiffré de l'alerte.

On chiffre seulement les textes du CIR et du CII (série BOI-BIC-RICI-10-10 et
rescrits) : pour les autres textes, l'impact est « non chiffré » et on dit pourquoi.

Utilisation :
    python -m src.simulateur.lien_veille
    -> reports/alertes_avec_impact.csv et reports/alertes_avec_impact.md
"""
import csv
from pathlib import Path

import pandas as pd

from src.simulateur.moteur import AVERTISSEMENT, REGLES, euros, regime_a
from src.simulateur.portefeuille import charger_portefeuille, impact_reforme, synthese

RACINE = Path(__file__).resolve().parents[2]
FICHIER_PREDICTIONS = RACINE / "data" / "processed" / "predictions_niveaux.csv"
DOSSIER_RAPPORTS = RACINE / "reports"

DEBUT_SIMULATEUR = "2015-01-01"          # premières règles connues du moteur
SERIE_CIR_CII = "BOI-BIC-RICI-10-10"     # attention : BOI-BIC-RICI-10-100 = crédit métiers d'art


def _regime(liste, jour):
    r = regime_a(liste, jour)
    return r["id"] if r else None


def est_chiffrable(alerte):
    """Renvoie (True, '') si le simulateur peut chiffrer l'alerte, sinon (False, raison)."""
    dispositifs = str(alerte.get("dispositifs") or "")
    if "CIR" not in dispositifs and "CII" not in dispositifs:
        return False, "dispositif non couvert par le simulateur"
    doc = str(alerte["doc_id"])
    if not (doc == SERIE_CIR_CII or doc.startswith(SERIE_CIR_CII + "-") or doc.startswith("BOI-RES-BIC")):
        return False, "texte hors calcul du CIR et du CII"
    if not alerte.get("date_old"):
        return False, "première version du texte (pas d'avant)"
    if alerte["date_new"] < DEBUT_SIMULATEUR:
        return False, "version antérieure à 2015 (hors période du simulateur)"
    avant = max(alerte["date_old"], DEBUT_SIMULATEUR)
    meme_cir = _regime(REGLES["cir"], avant) == _regime(REGLES["cir"], alerte["date_new"])
    meme_cii = _regime(REGLES["cii"], avant) == _regime(REGLES["cii"], alerte["date_new"])
    if meme_cir and meme_cii:
        return False, "pas de changement de taux ou d'assiette entre les deux versions"
    return True, ""


def transition(date_avant, date_apres):
    """Régimes traversés entre deux dates, ex. 'CIR_2020_2025 -> CIR_2025 ; CII_2023_2024 -> CII_2025'."""
    morceaux = []
    for cle in ("cir", "cii"):
        a, b = _regime(REGLES[cle], date_avant), _regime(REGLES[cle], date_apres)
        if a != b:
            morceaux.append(f"{a} -> {b}")
    return " ; ".join(morceaux)


def chiffrer_alertes(predictions, clients, niveau="critique"):
    """Une ligne par alerte du niveau demandé, avec l'impact sur le portefeuille."""
    cache = {}                                   # même couple de dates = même calcul
    lignes = []
    selection = predictions[predictions["niveau_predit"] == niveau].fillna("")
    for alerte in selection.to_dict("records"):
        ok, raison = est_chiffrable(alerte)
        ligne = {"change_id": alerte["change_id"], "doc_id": alerte["doc_id"],
                 "date_old": alerte.get("date_old", ""), "date_new": alerte["date_new"],
                 "actu_titre": alerte.get("actu_titre") or "", "source_url": alerte.get("source_url", ""),
                 "chiffre": ok, "transition": "", "raison_non_chiffre": raison, "impact_total": None,
                 "nb_clients_touches": 0, "client_le_plus_touche": "", "impact_client_max": None}
        if ok:
            cle = (max(alerte["date_old"], DEBUT_SIMULATEUR), alerte["date_new"])
            if cle not in cache:
                cache[cle] = impact_reforme(clients, *cle)
            detail = cache[cle]
            s = synthese(detail)
            plus_touche = max(detail, key=lambda d: abs(d["ecart_total"]))
            ligne.update(transition=transition(*cle), impact_total=s["ecart_total"], nb_clients_touches=s["nb_touches"],
                         client_le_plus_touche=plus_touche["client"],
                         impact_client_max=plus_touche["ecart_total"])
        lignes.append(ligne)
    return sorted(lignes, key=lambda l: (l["impact_total"] is None, l["impact_total"] or 0))


def ecrire_rapports(lignes, dossier=DOSSIER_RAPPORTS):
    colonnes = list(lignes[0].keys()) if lignes else []
    with open(dossier / "alertes_avec_impact.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)

    chiffrees = [l for l in lignes if l["chiffre"]]
    raisons = pd.Series([l["raison_non_chiffre"] for l in lignes if not l["chiffre"]]).value_counts()
    t = ["# Alertes critiques et impact en euros", "", f"> {AVERTISSEMENT}", "",
         f"- Alertes critiques (historique du BOFiP depuis 2012) : **{len(lignes)}**",
         f"- Alertes chiffrées par le simulateur : **{len(chiffrees)}**",
         "- Portefeuille utilisé : 25 clients fictifs (data/fictive/portefeuille_clients.csv)", "",
         "## Alertes chiffrées, regroupées par changement de règles", "",
         "Plusieurs textes du BOFiP sont mis à jour pour une même loi : on les regroupe.", "",
         "| Changement de règles | Textes concernés | Exemple | Clients touchés | Impact portefeuille | Client le plus touché |",
         "|---|---|---|---|---|---|"]
    groupes = {}
    for l in chiffrees:
        groupes.setdefault((l["transition"], l["impact_total"]), []).append(l)
    for (trans, impact), membres in sorted(groupes.items(), key=lambda kv: kv[0][1]):
        l = membres[0]
        t.append(f"| {trans} | {len(membres)} | {l['doc_id']} ({l['date_old']} → {l['date_new']}) | "
                 f"{l['nb_clients_touches']} | {euros(impact)} | "
                 f"{l['client_le_plus_touche']} ({euros(l['impact_client_max'])}) |")
    t += ["", "Quand deux versions d'un texte sont éloignées, l'impact cumule toutes les réformes "
          "entre les deux dates (colonne « Changement de règles »)."]
    t += ["", "## Alertes non chiffrées : pourquoi", "", "| Raison | Nombre |", "|---|---|"]
    t += [f"| {r} | {n} |" for r, n in raisons.items()]
    t += ["", "Une alerte non chiffrée reste envoyée au consultant : le simulateur ajoute "
          "une information, il ne filtre pas les alertes.", ""]
    (dossier / "alertes_avec_impact.md").write_text("\n".join(t), encoding="utf-8")


if __name__ == "__main__":
    predictions = pd.read_csv(FICHIER_PREDICTIONS)
    resultat = chiffrer_alertes(predictions, charger_portefeuille())
    ecrire_rapports(resultat)
    n = sum(l["chiffre"] for l in resultat)
    print(f"{len(resultat)} alertes critiques, dont {n} chiffrées en euros")
