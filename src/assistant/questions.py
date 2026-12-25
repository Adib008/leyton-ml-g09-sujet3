"""
Assistant de questions : poser une question en français sur les résultats du copilote.

Pas de grand modèle de langage ni de clé d'API : l'assistant reconnaît le type de
question avec des mots-clés (année, client, consultant, « risque », « forfait »…),
puis va chercher la réponse dans les résultats calculés par le projet. Chaque
réponse cite d'où vient le chiffre. S'il ne comprend pas, il le dit et propose des
exemples : il n'invente jamais une réponse.

Exemple :
    >>> repondre("Quel client perd le plus en 2025 ?")["texte"]
"""
import re
import unicodedata

from src.simulateur.moteur import REGLES, _source, comparer, euros, regime_a
from src.simulateur.portefeuille import REFORMES, charger_portefeuille, impact_reforme, synthese
from src.simulateur.verificateur_risque import declarations_fictives, verifier

EXEMPLES = [
    "Quel client perd le plus en 2025 ?",
    "Quel est l'impact total de la loi de finances 2020 ?",
    "Quels clients ont un risque de contrôle élevé ?",
    "Donne-moi le détail du client 24",
    "Quels sont les clients du consultant C02 ?",
    "Quel est le forfait de fonctionnement en 2025 ?",
    "Est-ce que les brevets sont éligibles en 2025 ?",
    "Quelle est la performance du modèle ?",
]

REFORME_PAR_ANNEE = {annee: nom for nom in REFORMES for annee in ("2020", "2023", "2025")
                     if nom.startswith(f"LF {annee}")}
SOURCE_PORTEFEUILLE = "simulateur, portefeuille de 25 clients fictifs"
SOURCE_RISQUE = "vérificateur de risque, déclarations 2025 fictives"
SOURCE_MODELE = "reports/resultats_comparaison_niveaux.md (60 lignes annotées à l'aveugle)"


def normaliser(texte):
    """Minuscules, sans accents ni ponctuation : « Élevé ? » -> « eleve »."""
    texte = unicodedata.normalize("NFKD", str(texte).lower())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", texte)


def _contient(texte, *mots):
    return any(re.search(rf"\b{m}", texte) for m in mots)


def _annee(texte):
    trouve = re.search(r"\b(20[12]\d)\b", texte)
    return trouve.group(1) if trouve else None


def _client(texte):
    trouve = re.search(r"\b(?:cl ?|client (?:fictif )?)0?(\d{1,2})\b", texte)
    return f"CL{int(trouve.group(1)):02d}" if trouve else None


def _consultant(texte):
    trouve = re.search(r"\bc ?0?([1-9])\b", texte)
    return f"C0{trouve.group(1)}" if trouve else None


def _choisir_reforme(annee):
    """Réforme de l'année demandée ; sinon la loi de finances 2025, en le disant."""
    if annee in REFORME_PAR_ANNEE:
        return REFORME_PAR_ANNEE[annee], ""
    note = (f" (Je connais les réformes de 2020, 2023 et 2025 : pas de réforme {annee} dans le "
            "simulateur, je réponds pour 2025.)" if annee else "")
    return REFORME_PAR_ANNEE["2025"], note


def _a_confirmer(regime, cle, famille=None):
    """Signale un paramètre marqué « à confirmer » (dans ce régime ou, si famille est
    donnée, dans un régime de la même famille qui documente ce paramètre)."""
    regimes = [regime] + (REGLES[famille] if famille else [])
    if any("[à confirmer]" in _source(r, cle) for r in regimes):
        return " (paramètre à confirmer dans le BOFiP)"
    return ""


def _reponse(texte, source, tableau=None):
    return {"texte": texte, "source": source, "tableau": tableau or [], "compris": True}


# ---------------------------------------------------------------- réponses
def _qui_perd_le_plus(clients, annee):
    reforme, note = _choisir_reforme(annee)
    lignes = impact_reforme(clients, *REFORMES[reforme])
    pire = lignes[0]
    top = [{"Client": l["client"], "Consultant": l["consultant_id"], "Écart": euros(l["ecart_total"])}
           for l in lignes[:5]]
    return _reponse(f"Pour la réforme « {reforme} », le client le plus touché est "
                    f"**{pire['client']}** ({pire['secteur']}, {pire['taille']}) : "
                    f"{euros(pire['credit_avant'])} → {euros(pire['credit_apres'])}, soit "
                    f"**{euros(pire['ecart_total'])}**. Son consultant est {pire['consultant_id']}.{note}",
                    SOURCE_PORTEFEUILLE, top)


def _impact_total(clients, annee):
    reforme, note = _choisir_reforme(annee)
    s = synthese(impact_reforme(clients, *REFORMES[reforme]))
    sens = "fait perdre" if s["ecart_total"] < 0 else "fait gagner"
    return _reponse(f"La réforme « {reforme} » {sens} **{euros(abs(s['ecart_total']))}** au "
                    f"portefeuille : {s['nb_touches']} clients touchés sur {s['nb_clients']} "
                    f"({s['nb_perdants']} perdant(s), {s['nb_gagnants']} gagnant(s)).{note}",
                    SOURCE_PORTEFEUILLE)


def _risque(clients):
    verifs = [(i, verifier(p, d)) for i, p, d in declarations_fictives(clients)]
    eleves = sorted([(i, v) for i, v in verifs if v.risque == "Élevé"],
                    key=lambda iv: -iv[1].montant_en_jeu)
    tableau = [{"Client": v.client, "Consultant": i["consultant_id"],
                "Déclaré en trop": euros(v.montant_en_jeu)} for i, v in eleves]
    return _reponse(f"**{len(eleves)} clients** ont un risque de contrôle élevé sur leur "
                    f"déclaration 2025, pour {euros(sum(v.montant_en_jeu for _, v in eleves))} "
                    "déclarés en trop. Le plus exposé : "
                    f"**{eleves[0][1].client}** ({euros(eleves[0][1].montant_en_jeu)}).",
                    SOURCE_RISQUE, tableau)


def _detail_client(clients, client_id, annee):
    trouve = [(i, p) for i, p in clients if i["client_id"] == client_id]
    if not trouve:
        return _reponse(f"Je ne trouve pas le client {client_id} : le portefeuille va de CL01 "
                        "à CL25.", SOURCE_PORTEFEUILLE)
    infos, profil = trouve[0]
    reforme, note = _choisir_reforme(annee)
    r = comparer(profil, *REFORMES[reforme])
    d = next(d for i, _, d in declarations_fictives(clients) if i["client_id"] == client_id)
    v = verifier(profil, d)
    points = [c.titre for c in v.constats if c.niveau == "anomalie"]
    texte = (f"**{profil.nom}** ({infos['secteur']}, {infos['taille']}, consultant "
             f"{infos['consultant_id']}). Réforme « {reforme} » : {euros(r['avant'].total)} → "
             f"{euros(r['apres'].total)}, soit **{euros(r['ecart_total'])}**. "
             f"Risque de contrôle 2025 : **{v.risque}**")
    texte += (f" ({', '.join(points).lower()})." if points else ".") + note
    return _reponse(texte, f"{SOURCE_PORTEFEUILLE} ; {SOURCE_RISQUE}")


def _consultant_clients(clients, consultant_id):
    lignes = [l for l in impact_reforme(clients, *REFORMES[REFORME_PAR_ANNEE["2025"]])
              if l["consultant_id"] == consultant_id]
    if not lignes:
        return _reponse(f"Le consultant {consultant_id} n'a aucun client dans le portefeuille "
                        "fictif.", SOURCE_PORTEFEUILLE)
    total = sum(l["ecart_total"] for l in lignes)
    tableau = [{"Client": l["client"], "Secteur": l["secteur"], "Écart LF 2025": euros(l["ecart_total"])}
               for l in lignes]
    return _reponse(f"Le consultant **{consultant_id}** suit **{len(lignes)} clients**. La loi de "
                    f"finances 2025 leur coûte au total **{euros(abs(total))}**.",
                    SOURCE_PORTEFEUILLE, tableau)


def _regle(texte, annee):
    jour = f"{annee or '2025'}-06-30"
    r = regime_a(REGLES["cir"], jour)
    cii = regime_a(REGLES["cii"], jour)
    if r is None:
        return _reponse("Le simulateur couvre les règles à partir de 2015.", "data/regles/regles_cir_cii.json")
    oui_non = lambda b: "oui" if b else "non"  # noqa: E731
    if _contient(texte, "brevet"):
        reponse = f"Brevets éligibles au CIR en {annee or '2025'} : **{oui_non(r['brevets_eligibles'])}**."
    elif _contient(texte, "veille"):
        reponse = f"Veille technologique éligible en {annee or '2025'} : **{oui_non(r['veille_eligible'])}**."
        if r["veille_eligible"]:
            reponse += (f" Plafond : {euros(r['plafond_veille'])}" + _a_confirmer(r, "plafond_veille", "cir") + ".")
    elif _contient(texte, "jeune", "docteur"):
        reponse = (f"Régime spécial « jeunes docteurs » en {annee or '2025'} : "
                   f"**{oui_non(r['jeunes_docteurs_regime_special'])}**.")
    elif _contient(texte, "cii", "innovation"):
        reponse = (f"Taux du CII en {annee or '2025'} : **{cii['taux']:.0%}** "
                   f"({cii['taux_dom']:.0%} outre-mer), plafond de dépenses "
                   f"{euros(cii['plafond_depenses'])}{_a_confirmer(cii, 'taux')}." if cii
                   else "Pas de CII à cette date.")
    else:
        reponse = (f"En {annee or '2025'} ({r['nom']}) : forfait de fonctionnement **"
                   f"{r['forfait_personnel']:.0%}** des dépenses de personnel, taux du CIR "
                   f"**{r['taux']:.0%}** jusqu'à 100 M€ puis {r['taux_au_dela_seuil']:.0%}.")
    return _reponse(reponse, "data/regles/regles_cir_cii.json (règles datées avec leur source BOFiP)")


def _modele():
    return _reponse("Le modèle « Prudent » détecte **86 %** des changements critiques (18 sur 21). "
                    "Environ 1 alerte critique sur 2 est une fausse alerte (précision 0,56) : "
                    "c'est voulu, rater un changement grave coûte plus cher. F1 macro **0,69**, "
                    "kappa 0,52.", SOURCE_MODELE)


def _aide():
    return {"texte": "Je réponds aux questions sur les résultats du copilote. Exemples :\n"
                     + "\n".join(f"- {e}" for e in EXEMPLES),
            "source": "", "tableau": [], "compris": True}


# ---------------------------------------------------------------- aiguillage
def repondre(question, clients=None):
    """Renvoie {texte, source, tableau, compris} pour une question en français."""
    texte = normaliser(question)
    if not texte.strip():
        return _aide()
    clients = clients if clients is not None else charger_portefeuille()
    annee = _annee(texte)
    client_id, consultant_id = _client(texte), _consultant(texte)

    if _contient(texte, "aide", "exemple", "que sais tu", "quoi demander", "bonjour", "salut", "salam"):
        return _aide()
    if client_id:
        return _detail_client(clients, client_id, annee)
    if consultant_id and _contient(texte, "consultant", "client", "portefeuille", "suit"):
        return _consultant_clients(clients, consultant_id)
    if _contient(texte, "risque", "controle", "redressement", "anomalie", "corriger"):
        return _risque(clients)
    if _contient(texte, "forfait", "taux", "eligible", "brevet", "veille", "jeune", "plafond", "regle"):
        return _regle(texte, annee)
    if _contient(texte, "modele", "performance", "precision", "rappel", "f1", "fiable", "detecte"):
        return _modele()
    if _contient(texte, "perd", "touche", "plus impacte", "pire", "le plus"):
        return _qui_perd_le_plus(clients, annee)
    if _contient(texte, "impact", "combien", "total", "coute", "perte", "loi de finances", "lf"):
        return _impact_total(clients, annee)
    return {"texte": "Je n'ai pas compris la question. Je ne réponds que sur les résultats du "
                     "projet, pour ne jamais inventer. Essayez par exemple :\n"
                     + "\n".join(f"- {e}" for e in EXEMPLES[:4]),
            "source": "", "tableau": [], "compris": False}
