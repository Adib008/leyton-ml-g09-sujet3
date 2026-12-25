"""
Vérificateur de risque de contrôle fiscal (CIR / CII).

Le simulateur calcule ce que le client DEVRAIT déclarer. Ce module compare avec ce
que le client A déclaré et signale les points qu'un contrôleur fiscal relèverait :
mauvais forfait, dépenses exclues encore déclarées, plafonds dépassés, écart de
montant. Chaque constat donne le montant en jeu et la source.

Exemple d'erreur fréquente : reprendre le modèle de déclaration de l'année
précédente après une loi de finances (forfait de 43 % au lieu de 40 %, brevets et
veille encore déclarés en 2025).

Utilisation :
    python -m src.simulateur.verificateur_risque
    -> reports/risque_controle.md et reports/risque_controle.csv
"""
import csv
from dataclasses import dataclass, field
from pathlib import Path

from src.simulateur.moteur import AVERTISSEMENT, REGLES, _source, calculer, euros, regime_a
from src.simulateur.portefeuille import charger_portefeuille

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_RAPPORTS = RACINE / "reports"

TOLERANCE_ECART = 1_000       # écart (en euros) toléré entre crédit déclaré et crédit calculé
SEUIL_RISQUE_ELEVE = 10_000   # montant en jeu au-delà duquel le risque est élevé
# Délai de reprise de l'administration : 3 ans (statut a_confirmer : le point de départ
# exact dépend de la date de dépôt de la déclaration 2069-A-SD).
DELAI_REPRISE_ANS = 3


@dataclass
class Declaration:
    """Ce que le client a déclaré pour un exercice."""
    annee: int
    forfait_personnel_utilise: float          # ex. 0.43
    credit_cir_declare: float
    credit_cii_declare: float = 0.0
    jeunes_docteurs_au_double: bool = False
    brevets_declares: float = 0.0
    veille_declaree: float = 0.0

    @property
    def date_depenses(self):
        return f"{self.annee}-06-30"


@dataclass
class Constat:
    niveau: str              # "anomalie", "a_verifier" ou "info"
    titre: str
    detail: str
    montant_en_jeu: float = 0.0
    source: str = ""
    ecart_global: bool = False   # True : écart total déclaré / calculé (le vrai montant en jeu)


@dataclass
class Verification:
    client: str
    annee: int
    constats: list = field(default_factory=list)

    @property
    def montant_en_jeu(self):
        """Écart total déclaré / calculé s'il existe ; sinon somme des anomalies détaillées.

        Les anomalies détaillées expliquent l'écart global : on ne les additionne pas
        avec lui (sinon le même euro serait compté deux fois).
        """
        anomalies = [c for c in self.constats if c.niveau == "anomalie"]
        globaux = [c for c in anomalies if c.ecart_global]
        retenus = globaux or anomalies
        return round(sum(c.montant_en_jeu for c in retenus), 2)

    @property
    def risque(self):
        anomalies = [c for c in self.constats if c.niveau == "anomalie"]
        if self.montant_en_jeu >= SEUIL_RISQUE_ELEVE or len(anomalies) >= 3:
            return "Élevé"
        if anomalies or any(c.niveau == "a_verifier" for c in self.constats):
            return "Moyen"
        return "Faible"


def _taux(regime, client):
    return regime["taux_dom"] if client.dom else regime["taux"]


def verifier(client, declaration, annee_controle=2026):
    """Compare la déclaration au calcul du simulateur et renvoie une Verification."""
    v = Verification(client.nom, declaration.annee)
    regime = regime_a(REGLES["cir"], declaration.date_depenses)
    if regime is None:
        v.constats.append(Constat("info", "Exercice hors période du simulateur", "Avant 2015."))
        return v
    taux = _taux(regime, client)

    # 1. Forfait de fonctionnement
    attendu = regime["forfait_personnel"]
    if abs(declaration.forfait_personnel_utilise - attendu) > 1e-9:
        en_jeu = (declaration.forfait_personnel_utilise - attendu) * client.personnel_chercheurs * taux
        v.constats.append(Constat(
            "anomalie", "Mauvais forfait de fonctionnement",
            f"{declaration.forfait_personnel_utilise:.0%} utilisé, {attendu:.0%} en vigueur "
            f"({regime['nom']})", max(en_jeu, 0.0), _source(regime, "forfait_personnel")))

    # 2. Brevets
    if declaration.brevets_declares and not regime["brevets_eligibles"]:
        v.constats.append(Constat(
            "anomalie", "Brevets déclarés alors qu'ils sont exclus",
            "Dépenses de brevets exclues pour les dépenses exposées depuis le 15/02/2025",
            declaration.brevets_declares * taux, _source(regime, "brevets")))

    # 3. Veille technologique
    if declaration.veille_declaree:
        if not regime["veille_eligible"]:
            v.constats.append(Constat(
                "anomalie", "Veille technologique déclarée alors qu'elle est exclue",
                "Exclue pour les dépenses exposées depuis le 15/02/2025",
                declaration.veille_declaree * taux, _source(regime, "veille_et_jeunes_docteurs")))
        elif declaration.veille_declaree > regime["plafond_veille"]:
            exces = declaration.veille_declaree - regime["plafond_veille"]
            v.constats.append(Constat(
                "anomalie", "Plafond de veille technologique dépassé",
                f"Plafond {euros(regime['plafond_veille'])}", exces * taux, _source(regime, "plafond_veille")))

    # 4. Jeunes docteurs
    if declaration.jeunes_docteurs_au_double and not regime["jeunes_docteurs_regime_special"]:
        v.constats.append(Constat(
            "anomalie", "Jeunes docteurs encore comptés au double",
            "Régime spécial supprimé pour les dépenses exposées depuis le 15/02/2025",
            client.personnel_jeunes_docteurs * (1 + 2.0 - attendu) * taux,
            _source(regime, "veille_et_jeunes_docteurs")))

    # 5. Sous-traitance : le plafond dépend du lien de dépendance
    st = REGLES["sous_traitance"]
    if (client.sous_traitance > st["plafond_avec_lien_dependance"]
            and not client.sous_traitance_lien_dependance):
        v.constats.append(Constat(
            "a_verifier", "Sous-traitance au-dessus de 2 M€",
            "Vérifier l'absence de lien de dépendance avec les sous-traitants "
            "(plafond 2 M€ si lien, 10 M€ sinon)", 0.0, st["source"]["boi"]))

    # 6. CII (l'écart global ci-dessous couvre aussi ce cas : le calcul donne 0 € hors PME)
    if declaration.credit_cii_declare and not client.pme:
        v.constats.append(Constat("anomalie", "CII déclaré par une entreprise qui n'est pas une PME",
                                  "Le CII est réservé aux PME", declaration.credit_cii_declare,
                                  "CGI art. 244 quater B, I, k"))

    # 7. Écart global entre déclaré et calculé
    calcul = calculer(client, declaration.date_depenses)
    for nom, declare, calcule in (("CIR", declaration.credit_cir_declare, calcul.credit_cir),
                                  ("CII", declaration.credit_cii_declare, calcul.credit_cii)):
        if abs(declare - calcule) > TOLERANCE_ECART:
            v.constats.append(Constat(
                "anomalie" if declare > calcule else "info",
                f"{nom} déclaré {'supérieur' if declare > calcule else 'inférieur'} au calcul",
                f"Déclaré {euros(declare)}, calculé {euros(calcule)}",
                max(declare - calcule, 0.0), ecart_global=True))

    # 8. Délai de reprise
    if annee_controle <= declaration.annee + 1 + DELAI_REPRISE_ANS:
        v.constats.append(Constat(
            "info", "Exercice encore contrôlable",
            f"Délai de reprise de {DELAI_REPRISE_ANS} ans (point de départ à confirmer)"))
    return v


# ---------------------------------------------------------------- démonstration
def declarations_fictives(clients, annee=2025):
    """Déclarations FICTIVES pour la démonstration.

    Un client sur trois reprend le modèle de l'année précédente (erreur fréquente
    après une loi de finances) ; un sur trois se trompe seulement de forfait ;
    les autres déclarent correctement.
    """
    resultat = []
    for i, (infos, profil) in enumerate(clients, start=1):
        juste = calculer(profil, f"{annee}-06-30")
        if i % 3 == 0:            # ancien modèle complet
            ancien = calculer(profil, f"{annee - 1}-12-31")
            d = Declaration(annee, 0.43, ancien.credit_cir, juste.credit_cii,
                            jeunes_docteurs_au_double=bool(profil.personnel_jeunes_docteurs),
                            brevets_declares=profil.brevets,
                            veille_declaree=profil.veille_technologique)
        elif i % 3 == 1:          # seulement le forfait
            ecart = 0.03 * profil.personnel_chercheurs * (0.5 if profil.dom else 0.3)
            d = Declaration(annee, 0.43, juste.credit_cir + ecart, juste.credit_cii)
        else:                     # déclaration correcte
            d = Declaration(annee, 0.40, juste.credit_cir, juste.credit_cii)
        resultat.append((infos, profil, d))
    return resultat


def ecrire_rapports(verifications, dossier=DOSSIER_RAPPORTS):
    with open(dossier / "risque_controle.csv", "w", newline="", encoding="utf-8") as f:
        e = csv.writer(f, lineterminator="\n")
        e.writerow(["client_id", "client", "consultant_id", "annee", "risque", "montant_en_jeu",
                    "niveau", "constat", "detail", "montant", "source"])
        for infos, v in verifications:
            for c in v.constats:
                e.writerow([infos["client_id"], v.client, infos["consultant_id"], v.annee, v.risque,
                            v.montant_en_jeu, c.niveau, c.titre, c.detail, round(c.montant_en_jeu, 2),
                            c.source])

    tries = sorted(verifications, key=lambda iv: -iv[1].montant_en_jeu)
    compte = {r: sum(v.risque == r for _, v in verifications) for r in ("Élevé", "Moyen", "Faible")}
    total = sum(v.montant_en_jeu for _, v in verifications)
    t = ["# Vérificateur de risque de contrôle fiscal (déclarations 2025 fictives)", "",
         f"> {AVERTISSEMENT}", "",
         "Les déclarations sont **fictives** : un client sur trois reprend le modèle de 2024, "
         "un sur trois se trompe seulement de forfait, les autres déclarent correctement.", "",
         f"- Risque élevé : **{compte['Élevé']}** clients · moyen : **{compte['Moyen']}** · "
         f"faible : **{compte['Faible']}**",
         f"- Montant total en jeu (crédit déclaré en trop) : **{euros(total)}**", "",
         "## Clients à corriger en priorité", "",
         "| Client | Consultant | Risque | Montant en jeu | Principaux constats |", "|---|---|---|---|---|"]
    for infos, v in tries[:10]:
        titres = "; ".join(c.titre for c in v.constats if c.niveau == "anomalie")[:160] or "—"
        t.append(f"| {v.client} | {infos['consultant_id']} | {v.risque} | {euros(v.montant_en_jeu)} | {titres} |")
    infos, v = tries[0]
    t += ["", f"## Exemple détaillé : {v.client}", "", "| Niveau | Constat | Détail | Montant | Source |",
          "|---|---|---|---|---|"]
    for c in v.constats:
        t.append(f"| {c.niveau} | {c.titre} | {c.detail} | {euros(c.montant_en_jeu)} | {c.source} |")
    t += ["", "## Limites", "",
          "- Le vérificateur contrôle les règles du simulateur, pas l'éligibilité des projets "
          "(caractère scientifique des travaux), qui reste l'expertise des consultants.",
          f"- Délai de reprise fixé à {DELAI_REPRISE_ANS} ans : le point de départ exact reste à "
          "confirmer dans le BOFiP.", ""]
    (dossier / "risque_controle.md").write_text("\n".join(t), encoding="utf-8")


if __name__ == "__main__":
    verifs = [(infos, verifier(profil, d))
              for infos, profil, d in declarations_fictives(charger_portefeuille())]
    ecrire_rapports(verifs)
    eleves = sum(v.risque == "Élevé" for _, v in verifs)
    print(f"{len(verifs)} déclarations vérifiées, {eleves} à risque élevé, "
          f"{euros(sum(v.montant_en_jeu for _, v in verifs))} en jeu")
