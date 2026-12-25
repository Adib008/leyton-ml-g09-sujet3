"""
Impact des lois de finances sur un portefeuille de clients (fictifs).

Pour chaque réforme, on garde les MÊMES dépenses et on change seulement les
règles (avant / après) : l'écart mesure l'effet de la réforme seule.

Utilisation :
    python -m src.simulateur.portefeuille
    -> reports/impact_portefeuille.md et reports/impact_portefeuille.csv
"""
import csv
from pathlib import Path

from src.simulateur.moteur import AVERTISSEMENT, ProfilClient, comparer, euros, evolution

RACINE = Path(__file__).resolve().parents[2]
FICHIER_PORTEFEUILLE = RACINE / "data" / "fictive" / "portefeuille_clients.csv"
DOSSIER_RAPPORTS = RACINE / "reports"

# Réformes étudiées : date des dépenses avant / après le changement de règles
REFORMES = {
    "LF 2020 : forfait de fonctionnement 50 % -> 43 %": ("2019-06-30", "2020-06-30"),
    "LF 2023 : taux du CII 20 % -> 30 %, frais de fonctionnement exclus": ("2022-06-30", "2023-06-30"),
    "LF 2025 : forfait 40 %, brevets, veille et jeunes docteurs exclus, CII 20 %": (
        "2024-12-31", "2025-06-30"),
}
ANNEES_FRISE = [f"{a}-06-30" for a in range(2019, 2026)]

CHAMPS_BOOLEENS = {"pme", "dom", "sous_traitance_lien_dependance"}
CHAMPS_MONTANTS = {"personnel_chercheurs", "personnel_jeunes_docteurs",
                   "dotations_amortissements", "sous_traitance", "brevets",
                   "veille_technologique", "subventions", "cii_personnel",
                   "cii_amortissements", "cii_autres"}


def _booleen(valeur):
    return str(valeur).strip().lower() in ("true", "1", "oui", "vrai")


def charger_portefeuille(chemin=FICHIER_PORTEFEUILLE):
    """Lit le CSV et renvoie une liste de (infos, ProfilClient)."""
    clients = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in csv.DictReader(f):
            profil = ProfilClient(
                nom=ligne["nom_fictif"],
                **{c: _booleen(ligne[c]) for c in CHAMPS_BOOLEENS},
                **{c: float(ligne[c]) for c in CHAMPS_MONTANTS},
            )
            infos = {k: ligne[k] for k in ("client_id", "secteur", "taille", "consultant_id")}
            clients.append((infos, profil))
    return clients


def impact_reforme(clients, date_avant, date_apres):
    """Une ligne par client, triée de l'impact le plus négatif au plus positif."""
    lignes = []
    for infos, profil in clients:
        r = comparer(profil, date_avant, date_apres)
        lignes.append({**infos, "client": profil.nom,
                       "credit_avant": r["avant"].total, "credit_apres": r["apres"].total,
                       "ecart_cir": r["ecart_cir"], "ecart_cii": r["ecart_cii"],
                       "ecart_total": r["ecart_total"]})
    return sorted(lignes, key=lambda l: l["ecart_total"])


def synthese(lignes):
    """Chiffres clés d'une réforme sur tout le portefeuille."""
    touches = [l for l in lignes if abs(l["ecart_total"]) >= 1]
    return {
        "nb_clients": len(lignes),
        "nb_touches": len(touches),
        "nb_perdants": sum(l["ecart_total"] < 0 for l in lignes),
        "nb_gagnants": sum(l["ecart_total"] > 0 for l in lignes),
        "ecart_total": round(sum(l["ecart_total"] for l in lignes), 2),
    }


def par_consultant(lignes):
    """Impact cumulé par consultant (qui doit prévenir ses clients)."""
    totaux = {}
    for l in lignes:
        t = totaux.setdefault(l["consultant_id"], {"nb_clients": 0, "ecart_total": 0.0})
        t["nb_clients"] += 1
        t["ecart_total"] = round(t["ecart_total"] + l["ecart_total"], 2)
    return dict(sorted(totaux.items(), key=lambda kv: kv[1]["ecart_total"]))


def frise_portefeuille(clients, dates=ANNEES_FRISE):
    """Crédit total du portefeuille (mêmes dépenses) selon les règles de chaque année."""
    totaux = {d: 0.0 for d in dates}
    for _, profil in clients:
        for point in evolution(profil, dates):
            totaux[point["date"]] += point["total"]
    return [{"annee": d[:4], "credit_total": round(v, 2)} for d, v in totaux.items()]


def analyser(clients):
    return {nom: impact_reforme(clients, *dates) for nom, dates in REFORMES.items()}


# ---------------------------------------------------------------- rapports
def ecrire_csv(resultats, chemin):
    colonnes = ["reforme", "client_id", "client", "secteur", "taille", "consultant_id",
                "credit_avant", "credit_apres", "ecart_cir", "ecart_cii", "ecart_total"]
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        ecrivain.writeheader()
        for reforme, lignes in resultats.items():
            for l in lignes:
                ecrivain.writerow({"reforme": reforme, **{c: l[c] for c in colonnes[1:]}})


def ecrire_markdown(clients, resultats, chemin):
    t = ["# Impact des lois de finances sur le portefeuille (clients fictifs)", "",
         f"> {AVERTISSEMENT}", "",
         f"Portefeuille : **{len(clients)} clients fictifs** (data/fictive/portefeuille_clients.csv). "
         "Pour chaque réforme, les dépenses restent identiques : seul le jeu de règles change.", "",
         "## Synthèse par réforme", "",
         "| Réforme | Clients touchés | Perdants | Gagnants | Impact total |",
         "|---|---|---|---|---|"]
    for reforme, lignes in resultats.items():
        s = synthese(lignes)
        t.append(f"| {reforme} | {s['nb_touches']} / {s['nb_clients']} | {s['nb_perdants']} | "
                 f"{s['nb_gagnants']} | {euros(s['ecart_total'])} |")

    for reforme, lignes in resultats.items():
        t += ["", f"## {reforme}", "", "### Clients les plus touchés", "",
              "| Client | Secteur | Taille | Consultant | Avant | Après | Écart |",
              "|---|---|---|---|---|---|---|"]
        for l in lignes[:5]:
            t.append(f"| {l['client']} | {l['secteur']} | {l['taille']} | {l['consultant_id']} | "
                     f"{euros(l['credit_avant'])} | {euros(l['credit_apres'])} | "
                     f"{euros(l['ecart_total'])} |")
        t += ["", "### Par consultant", "", "| Consultant | Clients | Impact cumulé |",
              "|---|---|---|"]
        for cid, v in par_consultant(lignes).items():
            t.append(f"| {cid} | {v['nb_clients']} | {euros(v['ecart_total'])} |")

    t += ["", "## Frise 2019-2025 (mêmes dépenses, règles de chaque année)", "",
          "| Année | Crédit total du portefeuille |", "|---|---|"]
    for p in frise_portefeuille(clients):
        t.append(f"| {p['annee']} | {euros(p['credit_total'])} |")
    t += ["", "## Limites", "",
          "- Clients et montants fictifs, générés avec une graine fixe (reproductible).",
          "- Les paramètres marqués « a_confirmer » dans data/regles/regles_cir_cii.json "
          "restent à vérifier dans le BOFiP.",
          "- Le simulateur ne couvre pas tous les cas (plafonds de frais de défense de "
          "brevets, normalisation, CICo, JEI) : voir docs/simulateur.md.", ""]
    chemin.write_text("\n".join(t), encoding="utf-8")


if __name__ == "__main__":
    portefeuille = charger_portefeuille()
    resultats = analyser(portefeuille)
    DOSSIER_RAPPORTS.mkdir(exist_ok=True)
    ecrire_csv(resultats, DOSSIER_RAPPORTS / "impact_portefeuille.csv")
    ecrire_markdown(portefeuille, resultats, DOSSIER_RAPPORTS / "impact_portefeuille.md")
    for reforme, lignes in resultats.items():
        s = synthese(lignes)
        print(f"{reforme} : {euros(s['ecart_total'])} ({s['nb_touches']} clients touchés)")
