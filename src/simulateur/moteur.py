"""
Moteur de calcul du simulateur d'impact (CIR et CII).

Idée : les règles fiscales sont des DONNÉES datées et sourcées
(data/regles/regles_cir_cii.json). Le moteur choisit le régime en vigueur
à une date de dépenses, calcule le crédit d'impôt poste par poste, et garde
pour chaque ligne la règle appliquée et sa source BOFiP.

On peut ainsi :
  - calculer le CIR et le CII d'un client à une date ;
  - comparer deux dates (avant / après un changement de doctrine) ;
  - tracer l'évolution du crédit d'un même client sur plusieurs années.

Le résultat est une ESTIMATION indicative : il ne remplace ni la déclaration
2069-A-SD ni l'analyse d'un consultant.

Utilisation :
    from src.simulateur.moteur import ProfilClient, calculer, comparer
    client = ProfilClient(nom="Exemple", pme=True, personnel_chercheurs=500_000)
    resultat = calculer(client, "2024-06-30")
"""
import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
FICHIER_REGLES = RACINE / "data" / "regles" / "regles_cir_cii.json"

AVERTISSEMENT = ("Estimation indicative fondée sur la doctrine publiée (BOFiP). Elle ne remplace "
                 "ni la déclaration n° 2069-A-SD ni l'analyse d'un consultant.")


# ---------------------------------------------------------------- données d'entrée
@dataclass
class ProfilClient:
    """Dépenses annuelles d'un client (en euros). Les montants négatifs sont refusés."""
    nom: str = "Client"
    pme: bool = True
    dom: bool = False
    # CIR
    personnel_chercheurs: float = 0.0          # chercheurs et techniciens (hors jeunes docteurs)
    personnel_jeunes_docteurs: float = 0.0     # jeunes docteurs dans leurs 24 premiers mois (CDI)
    dotations_amortissements: float = 0.0      # immobilisations affectées à la recherche
    sous_traitance: float = 0.0                # organismes privés agréés
    sous_traitance_lien_dependance: bool = False
    brevets: float = 0.0                       # prise, maintenance, défense, amortissement de brevets
    veille_technologique: float = 0.0
    subventions: float = 0.0                   # aides publiques à déduire de l'assiette
    # CII (PME uniquement)
    cii_personnel: float = 0.0
    cii_amortissements: float = 0.0
    cii_autres: float = 0.0                    # sous-traitance de conception, brevets de design, etc.

    def __post_init__(self):
        for nom, valeur in asdict(self).items():
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
                continue
            if valeur < 0:
                raise ValueError(f"Montant négatif interdit : {nom} = {valeur}")


@dataclass
class Ligne:
    poste: str
    montant: float
    regle: str
    source: str = ""


@dataclass
class Resultat:
    client: str
    date_depenses: str
    regime_cir: str
    regime_cii: str
    lignes_cir: list = field(default_factory=list)
    lignes_cii: list = field(default_factory=list)
    assiette_cir: float = 0.0
    credit_cir: float = 0.0
    assiette_cii: float = 0.0
    credit_cii: float = 0.0
    alertes: list = field(default_factory=list)

    @property
    def total(self):
        return round(self.credit_cir + self.credit_cii, 2)


# ---------------------------------------------------------------- règles
def charger_regles(chemin=FICHIER_REGLES):
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


REGLES = charger_regles()


def _date(valeur):
    return valeur if isinstance(valeur, date) else date.fromisoformat(str(valeur))


def regime_a(liste, jour):
    """Régime dont la période contient la date des dépenses (ou None)."""
    jour = _date(jour)
    for regime in liste:
        if _date(regime["debut"]) <= jour <= _date(regime["fin"]):
            return regime
    return None


def _source(regime, cle):
    source = regime.get("sources", {}).get(cle)
    if not source:
        return ""
    texte = source.get("boi", "")
    if source.get("statut") == "a_confirmer":
        texte += " [à confirmer]"
    return texte


# ---------------------------------------------------------------- calcul CIR
def _credit_par_tranche(assiette, regime, dom):
    taux = regime["taux_dom"] if dom else regime["taux"]
    seuil = regime["seuil_taux_reduit"]
    return min(assiette, seuil) * taux + max(0.0, assiette - seuil) * regime["taux_au_dela_seuil"]


def calculer_cir(client, regime):
    lignes = []
    special = regime["jeunes_docteurs_regime_special"]

    lignes.append(Ligne("Personnel de recherche", client.personnel_chercheurs,
                        "Salaires et charges des chercheurs et techniciens"))
    if client.personnel_jeunes_docteurs:
        coef = 2 if special else 1
        lignes.append(Ligne("Personnel jeunes docteurs", coef * client.personnel_jeunes_docteurs,
                            "Pris pour le double de leur montant (24 premiers mois)" if special
                            else "Régime jeunes docteurs supprimé : montant réel",
                            _source(regime, "jeunes_docteurs" if special
                                    else "veille_et_jeunes_docteurs")))

    forfait = regime["forfait_personnel"]
    lignes.append(Ligne("Fonctionnement (forfait personnel)",
                        forfait * client.personnel_chercheurs,
                        f"{forfait:.0%} des dépenses de personnel", _source(regime, "forfait_personnel")))
    if client.personnel_jeunes_docteurs:
        taux_jd = 2.0 if special else forfait
        lignes.append(Ligne("Fonctionnement (jeunes docteurs)",
                            taux_jd * client.personnel_jeunes_docteurs,
                            f"{taux_jd:.0%} du montant réellement engagé",
                            _source(regime, "jeunes_docteurs" if special else "forfait_personnel")))

    lignes.append(Ligne("Dotations aux amortissements", client.dotations_amortissements,
                        "Immobilisations affectées à la recherche"))
    lignes.append(Ligne("Fonctionnement (forfait amortissements)",
                        regime["forfait_amortissements"] * client.dotations_amortissements,
                        f"{regime['forfait_amortissements']:.0%} des dotations aux amortissements",
                        _source(regime, "forfait_amortissements") or "BOI-BIC-RICI-10-10-20-25"))

    if client.brevets:
        lignes.append(Ligne("Brevets", client.brevets if regime["brevets_eligibles"] else 0.0,
                            "Éligibles" if regime["brevets_eligibles"]
                            else "Exclus pour les dépenses exposées depuis le 15/02/2025",
                            _source(regime, "brevets")))
    if client.veille_technologique:
        retenu = (min(client.veille_technologique, regime["plafond_veille"])
                  if regime["veille_eligible"] else 0.0)
        lignes.append(Ligne("Veille technologique", retenu,
                            f"Plafonnée à {regime['plafond_veille']:,.0f} €".replace(",", " ")
                            if regime["veille_eligible"]
                            else "Exclue pour les dépenses exposées depuis le 15/02/2025",
                            _source(regime, "plafond_veille" if regime["veille_eligible"]
                                    else "veille_et_jeunes_docteurs")))

    if client.sous_traitance:
        st = REGLES["sous_traitance"]
        plafond = (st["plafond_avec_lien_dependance"] if client.sous_traitance_lien_dependance
                   else st["plafond_sans_lien_dependance"])
        lignes.append(Ligne("Sous-traitance", min(client.sous_traitance, plafond),
                            f"Plafond de {plafond / 1e6:.0f} M€", st["source"]["boi"]))

    if client.subventions:
        lignes.append(Ligne("Subventions publiques", -client.subventions,
                            "Déduites de l'assiette", "CGI art. 244 quater B, III"))

    assiette = max(0.0, sum(l.montant for l in lignes))
    credit = _credit_par_tranche(assiette, regime, client.dom)
    return lignes, assiette, credit


# ---------------------------------------------------------------- calcul CII
def calculer_cii(client, regime_cii, regime_cir):
    total_saisi = client.cii_personnel + client.cii_amortissements + client.cii_autres
    if not total_saisi:
        return [], 0.0, 0.0, []
    if not client.pme:
        return [], 0.0, 0.0, ["CII réservé aux PME : aucun crédit calculé."]
    if regime_cii is None:
        return [], 0.0, 0.0, ["Aucun régime CII en vigueur à cette date."]

    lignes = [Ligne("Personnel (innovation)", client.cii_personnel, "Conception de prototypes"),
              Ligne("Amortissements (innovation)", client.cii_amortissements, ""),
              Ligne("Autres dépenses d'innovation", client.cii_autres, "")]
    if regime_cii["fonctionnement_inclus"] and regime_cir:
        lignes.append(Ligne("Fonctionnement (innovation)",
                            regime_cir["forfait_personnel"] * client.cii_personnel
                            + regime_cir["forfait_amortissements"] * client.cii_amortissements,
                            "Forfait de fonctionnement du CIR (jusqu'au 31/12/2022)",
                            _source(regime_cii, "fonctionnement")))
    base = sum(l.montant for l in lignes)
    plafond = regime_cii["plafond_depenses"]
    alertes = []
    if base > plafond:
        alertes.append(f"Dépenses d'innovation plafonnées à {plafond:,.0f} €".replace(",", " "))
    assiette = min(base, plafond)
    taux = regime_cii["taux_dom"] if client.dom else regime_cii["taux"]
    lignes.append(Ligne("Taux appliqué", 0.0, f"{taux:.0%}",
                        _source(regime_cii, "taux_dom" if client.dom else "taux")))
    return lignes, assiette, assiette * taux, alertes


# ---------------------------------------------------------------- API
def calculer(client, date_depenses):
    """Calcule le CIR et le CII du client pour des dépenses exposées à cette date."""
    regime_cir = regime_a(REGLES["cir"], date_depenses)
    regime_cii = regime_a(REGLES["cii"], date_depenses)
    resultat = Resultat(client.nom, str(_date(date_depenses)),
                        regime_cir["nom"] if regime_cir else "aucun",
                        regime_cii["nom"] if regime_cii else "aucun")
    if regime_cir:
        resultat.lignes_cir, resultat.assiette_cir, resultat.credit_cir = calculer_cir(
            client, regime_cir)
    else:
        resultat.alertes.append("Date hors de la période couverte par le simulateur (depuis 2015).")
    (resultat.lignes_cii, resultat.assiette_cii, resultat.credit_cii,
     alertes_cii) = calculer_cii(client, regime_cii, regime_cir)
    resultat.alertes += alertes_cii
    resultat.credit_cir = round(resultat.credit_cir, 2)
    resultat.credit_cii = round(resultat.credit_cii, 2)
    return resultat


def comparer(client, date_avant, date_apres):
    """Impact d'un changement de règles sur un même profil de dépenses."""
    avant, apres = calculer(client, date_avant), calculer(client, date_apres)
    return {
        "client": client.nom,
        "avant": avant,
        "apres": apres,
        "ecart_cir": round(apres.credit_cir - avant.credit_cir, 2),
        "ecart_cii": round(apres.credit_cii - avant.credit_cii, 2),
        "ecart_total": round(apres.total - avant.total, 2),
    }


def evolution(client, dates):
    """Crédit total du même client selon les règles de chaque date (frise)."""
    return [{"date": str(_date(d)), "regime_cir": r.regime_cir, "cir": r.credit_cir,
             "cii": r.credit_cii, "total": r.total}
            for d, r in ((d, calculer(client, d)) for d in dates)]


def euros(montant):
    return f"{montant:,.0f} €".replace(",", " ")


if __name__ == "__main__":
    exemple = ProfilClient(nom="Start-up deeptech (fictive)", pme=True,
                           personnel_chercheurs=600_000, personnel_jeunes_docteurs=80_000,
                           dotations_amortissements=120_000, brevets=40_000,
                           veille_technologique=25_000, subventions=50_000,
                           cii_personnel=150_000, cii_amortissements=20_000)
    impact = comparer(exemple, "2024-12-31", "2025-06-30")
    for cle in ("avant", "apres"):
        r = impact[cle]
        print(f"{r.date_depenses} – {r.regime_cir} : CIR {euros(r.credit_cir)}, "
              f"CII {euros(r.credit_cii)}, total {euros(r.total)}")
    print(f"Impact de la loi de finances 2025 : {euros(impact['ecart_total'])}")
    print(AVERTISSEMENT)
