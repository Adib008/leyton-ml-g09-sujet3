"""
Note d'impact client : une page claire, prête à relire puis à envoyer au client.

Contenu : ce qui change (réforme), le crédit avant / après, le détail ligne par
ligne avec les sources, les points à corriger (vérificateur de risque) et un
avertissement. Le consultant valide toujours la note avant l'envoi.

Format : HTML autonome (aucune bibliothèque en plus). Le navigateur l'exporte en
PDF avec « Imprimer > Enregistrer en PDF ». Tout texte inséré est échappé.

Utilisation :
    python -m src.simulateur.note_client            # notes des 5 clients les plus touchés
    -> reports/notes_clients/<client_id>.html
"""
import html
from datetime import date
from pathlib import Path

from src.simulateur.moteur import AVERTISSEMENT, comparer, euros
from src.simulateur.portefeuille import REFORMES, charger_portefeuille, impact_reforme
from src.simulateur.verificateur_risque import declarations_fictives, verifier

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_NOTES = RACINE / "reports" / "notes_clients"
REFORME_PAR_DEFAUT = list(REFORMES)[-1]          # loi de finances 2025

STYLE = """
body{font-family:Arial,Helvetica,sans-serif;color:#0f1b2d;max-width:760px;margin:32px auto;
     padding:0 24px;line-height:1.5}
h1{font-size:22px;margin:0 0 4px} h2{font-size:16px;margin:24px 0 8px}
.meta{color:#475569;font-size:13px} .cartes{display:flex;gap:12px;margin:16px 0}
.carte{flex:1;border:1px solid #e2e8f0;border-radius:8px;padding:12px}
.carte b{display:block;font-size:20px} .impact{background:#fff7ed;border-color:#fed7aa}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{border-bottom:1px solid #e2e8f0;padding:6px;text-align:left}
td.n{text-align:right;white-space:nowrap} .avert{font-size:12px;color:#475569;
     border-top:1px solid #e2e8f0;margin-top:24px;padding-top:8px}
.valid{border:1px dashed #0f766e;padding:8px;font-size:13px;margin-top:16px}
@media print{body{margin:0}}
"""


def _e(texte):
    return html.escape(str(texte), quote=True)


def _lignes_comparees(avant, apres):
    """Assemble les lignes CIR avant / après par poste (même ordre que le moteur)."""
    postes = []
    for l in avant.lignes_cir + apres.lignes_cir:
        if l.poste not in postes:
            postes.append(l.poste)
    a = {l.poste: l for l in avant.lignes_cir}
    b = {l.poste: l for l in apres.lignes_cir}
    for p in postes:
        m_a = a[p].montant if p in a else 0.0
        m_b = b[p].montant if p in b else 0.0
        source = (b.get(p) or a.get(p)).source
        yield p, m_a, m_b, m_b - m_a, source


def generer_note(infos, profil, reforme=REFORME_PAR_DEFAUT, verification=None, jour=None):
    """Renvoie le HTML de la note pour un client."""
    date_avant, date_apres = REFORMES[reforme]
    r = comparer(profil, date_avant, date_apres)
    avant, apres = r["avant"], r["apres"]
    pct = (r["ecart_total"] / avant.total * 100) if avant.total else 0.0
    jour = jour or date.today().isoformat()

    lignes = "".join(
        f"<tr><td>{_e(p)}</td><td class='n'>{_e(euros(a))}</td><td class='n'>{_e(euros(b))}</td>"
        f"<td class='n'>{_e(euros(d))}</td><td>{_e(s)}</td></tr>"
        for p, a, b, d, s in _lignes_comparees(avant, apres) if a or b)

    constats = ""
    if verification is not None:
        points = [c for c in verification.constats if c.niveau in ("anomalie", "a_verifier")]
        if points:
            items = "".join(f"<li><b>{_e(c.titre)}</b> : {_e(c.detail)}</li>" for c in points)
            constats = (f"<h2>Points à corriger avant un contrôle (risque {_e(verification.risque)})</h2>"
                        f"<ul>{items}</ul><p>Montant déclaré en trop : "
                        f"<b>{_e(euros(verification.montant_en_jeu))}</b></p>")

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>Note d'impact – {_e(profil.nom)}</title><style>{STYLE}</style></head><body>
<p class="meta">Note d'impact réglementaire · {_e(jour)} · consultant {_e(infos.get('consultant_id', ''))}</p>
<h1>{_e(profil.nom)} : effet de la réforme sur votre crédit d'impôt</h1>
<p class="meta">{_e(reforme)}</p>
<div class="cartes">
  <div class="carte">Avant ({_e(avant.regime_cir)})<b>{_e(euros(avant.total))}</b></div>
  <div class="carte">Après ({_e(apres.regime_cir)})<b>{_e(euros(apres.total))}</b></div>
  <div class="carte impact">Impact<b>{_e(euros(r['ecart_total']))}</b>{_e(f'{pct:+.1f} %')}</div>
</div>
<h2>Détail de l'assiette du CIR</h2>
<table><tr><th>Poste</th><th>Avant</th><th>Après</th><th>Écart</th><th>Source</th></tr>{lignes}</table>
<p>CII : {_e(euros(avant.credit_cii))} → {_e(euros(apres.credit_cii))}
({_e(euros(r['ecart_cii']))}).</p>
{constats}
<div class="valid">Validation du consultant : ☐ chiffres relus · ☐ note envoyée au client</div>
<p class="avert">{_e(AVERTISSEMENT)} Montants calculés à dépenses identiques, seules les règles changent.</p>
</body></html>
"""


def generer_notes(nombre=5, dossier=DOSSIER_NOTES, reforme=REFORME_PAR_DEFAUT):
    """Écrit les notes des clients les plus touchés par la réforme et renvoie leurs chemins."""
    clients = charger_portefeuille()
    plus_touches = [l["client_id"] for l in impact_reforme(clients, *REFORMES[reforme])[:nombre]]
    verifs = {i["client_id"]: verifier(p, d) for i, p, d in declarations_fictives(clients)}
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = []
    for infos, profil in clients:
        if infos["client_id"] in plus_touches:
            chemin = dossier / f"{infos['client_id']}.html"
            chemin.write_text(generer_note(infos, profil, reforme, verifs[infos["client_id"]]),
                              encoding="utf-8")
            chemins.append(chemin)
    return chemins


if __name__ == "__main__":
    for c in generer_notes():
        print(f"Note écrite : {c.relative_to(RACINE)}")
