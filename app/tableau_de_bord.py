"""
Tableau de bord du copilote de veille reglementaire (Streamlit).

Lancer en local (depuis la racine du depot) :
    pip install -r requirements.txt
    streamlit run app/tableau_de_bord.py

4 onglets :
  - Alertes     : chiffres cles, filtres, liste des changements et evolution ;
  - Consultants : charge de chaque consultant et son resume periodique ;
  - Modele      : comparaison des approches et matrice de confusion ;
  - Securite    : journal des alertes et integrite des donnees.

Donnees : textes publics du BOFiP et consultants FICTIFS ; aucun envoi reel.
"""
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import donnees  # noqa: E402

COULEURS = {"critique": "#c0392b", "informatif": "#2e86c1", "bruit": "#95a5a6"}

st.set_page_config(page_title="Copilote de veille réglementaire – Leyton G09",
                   page_icon="📑", layout="wide")


@st.cache_data(show_spinner="Chargement des changements BOFiP…")
def changements():
    return donnees.charger_changements()


@st.cache_data
def charge():
    return donnees.charge_par_consultant()


@st.cache_data
def modeles():
    return donnees.resultats_modeles()


# ---------------------------------------------------------------- en-tete
st.title("📑 Copilote de veille réglementaire")
st.caption("Projet industriel ESISA × Leyton CognitX – Groupe 09 · Changements de la doctrine "
           "fiscale (BOFiP) sur le CIR, le CII, le CICo et le JEI · Consultants fictifs, "
           "envoi simulé")

tous = changements()

# ---------------------------------------------------------------- filtres
with st.sidebar:
    st.header("Filtres")
    niveaux = st.multiselect("Niveau", donnees.NIVEAUX, default=["critique", "informatif"],
                             placeholder="Tous les niveaux")
    dispositifs = st.multiselect("Dispositif", donnees.DISPOSITIFS + ["aucun"],
                                 placeholder="Tous les dispositifs",
                                 help="« aucun » : règles générales BIC sans dispositif cité")
    date_min, date_max = tous["date_new"].min().date(), tous["date_new"].max().date()
    debut_defaut = max(date_min, (tous["date_new"].max() - pd.Timedelta(days=365)).date())
    periode = st.date_input("Période", value=(debut_defaut, date_max),
                            min_value=date_min, max_value=date_max)
    recherche = st.text_input("Recherche (titre ou identifiant BOI)")
    st.divider()
    st.caption(f"Données du {date_min} au {date_max} · {len(tous)} changements")

debut, fin = (periode if isinstance(periode, tuple) and len(periode) == 2
              else (debut_defaut, date_max))
choisis = donnees.filtrer(tous, niveaux, dispositifs, debut, fin, recherche)

onglet_alertes, onglet_consultants, onglet_modele, onglet_securite = st.tabs(
    ["🚨 Alertes", "👥 Consultants", "🧠 Modèle", "🔒 Sécurité"])

# ---------------------------------------------------------------- alertes
with onglet_alertes:
    chiffres = donnees.chiffres_cles(donnees.filtrer(tous, None, dispositifs, debut, fin,
                                                     recherche))
    colonnes = st.columns(4)
    colonnes[0].metric("Changements sur la période", chiffres["changements"])
    colonnes[1].metric("Critiques", chiffres["critiques"])
    colonnes[2].metric("Informatifs", chiffres["informatifs"])
    colonnes[3].metric("Liés à CIR / CII / CICo / JEI", chiffres["dispositifs_leyton"])

    mois = donnees.par_mois(choisis)
    if not mois.empty:
        long = mois.reset_index().melt("mois", var_name="niveau", value_name="changements")
        graphique = (alt.Chart(long).mark_bar()
                     .encode(x=alt.X("mois:N", title=None),
                             y=alt.Y("changements:Q", title="Changements"),
                             color=alt.Color("niveau:N", title="Niveau",
                                             scale=alt.Scale(domain=list(COULEURS),
                                                             range=list(COULEURS.values()))),
                             tooltip=["mois", "niveau", "changements"])
                     .properties(height=260))
        st.altair_chart(graphique, use_container_width=True)

    st.subheader(f"{len(choisis)} changement(s)")
    affichage = choisis.sort_values(["date_new", "proba_critique"], ascending=[False, False])
    st.dataframe(
        affichage[["date_new", "niveau_predit", "dispositifs", "doc_id", "titre",
                   "ce_qui_change", "proba_critique", "raison_critique", "source_url"]],
        hide_index=True, use_container_width=True, height=460,
        column_config={
            "date_new": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
            "niveau_predit": st.column_config.TextColumn("Niveau"),
            "dispositifs": st.column_config.TextColumn("Dispositifs"),
            "doc_id": st.column_config.TextColumn("Document"),
            "titre": st.column_config.TextColumn("Titre", width="large"),
            "ce_qui_change": st.column_config.TextColumn("Ce qui change", width="large"),
            "proba_critique": st.column_config.ProgressColumn(
                "Proba. critique", min_value=0.0, max_value=1.0, format="%.2f"),
            "raison_critique": st.column_config.TextColumn("Décision par"),
            "source_url": st.column_config.LinkColumn("BOFiP", display_text="Ouvrir"),
        })
    st.download_button("Télécharger la sélection (CSV)",
                       affichage.drop(columns=["liste_dispositifs"]).to_csv(index=False)
                       .encode("utf-8-sig"),
                       file_name="changements_filtres.csv", mime="text/csv")

# ---------------------------------------------------------------- consultants
with onglet_consultants:
    tableau = charge()
    st.subheader("Charge d'alertes critiques par consultant (12 derniers mois)")
    st.dataframe(
        tableau, hide_index=True, use_container_width=True,
        column_config={
            "consultant_id": "Id", "nom_fictif": "Nom (fictif)", "role": "Rôle",
            "canal_alerte": "Canal", "frequence_synthese": "Résumé",
            "dispositifs_suivis": "Dispositifs suivis",
            "alertes_critiques": st.column_config.NumberColumn("Alertes critiques"),
            "priorite_haute": st.column_config.NumberColumn("Dont priorité haute"),
        })
    st.caption("Le responsable de la veille reçoit plus d'alertes : il filtre aussi les "
               "règles générales qui ne citent aucun dispositif.")

    choix = st.selectbox("Voir le résumé de", tableau["consultant_id"],
                         format_func=lambda c: f"{c} – " + tableau.set_index(
                             "consultant_id").loc[c, "role"])
    resume = donnees.lire_resume(choix)
    with st.container(border=True):
        st.markdown(resume or "Aucun résumé généré pour ce consultant.")

# ---------------------------------------------------------------- modele
with onglet_modele:
    evaluation, matrice, retenue = modeles()
    st.subheader("Évaluation sur 60 changements annotés à l'aveugle")
    st.markdown(f"Approche retenue : **{retenue}** — critère fixé à l'avance : détecter au "
                "moins 80 % des changements critiques, puis le meilleur F1 macro.")
    if not evaluation.empty:
        strict = evaluation[evaluation["Entraînement"].str.startswith("strict")]
        gauche, droite = st.columns([3, 2])
        with gauche:
            st.dataframe(strict.drop(columns="Entraînement"), hide_index=True,
                         use_container_width=True)
            st.caption("« strict » : aucune version d'un document de test n'est vue à "
                       "l'entraînement. IC 95 % : intervalle de confiance par bootstrap.")
        with droite:
            points = (alt.Chart(strict).mark_circle(size=160)
                      .encode(x=alt.X("F1 macro:Q", title="F1 macro",
                                      scale=alt.Scale(domain=[0, 1])),
                              y=alt.Y("Rappel critique:Q", title="Rappel critique",
                                      scale=alt.Scale(domain=[0, 1.05])),
                              tooltip=["Approche", "F1 macro", "Rappel critique"],
                              color=alt.value("#2e86c1"))
                      .properties(height=300))
            seuil = alt.Chart(pd.DataFrame({"y": [0.8]})).mark_rule(
                strokeDash=[4, 4], color="#c0392b").encode(y=alt.Y("y:Q", title="Rappel critique"))
            st.altair_chart(points + seuil, use_container_width=True)
            st.caption("Ligne rouge : exigence métier (rappel critique ≥ 0,80).")
    if not matrice.empty:
        st.subheader("Matrice de confusion de l'approche retenue")
        st.dataframe(matrice, use_container_width=True)
    st.info("Les détails (validation croisée, erreurs, limites) sont dans "
            "`reports/resultats_comparaison_niveaux.md`.")

# ---------------------------------------------------------------- securite
with onglet_securite:
    etat = donnees.etat_securite()
    gauche, droite = st.columns(2)
    with gauche:
        st.subheader("Journal des alertes")
        if etat["journal_ok"]:
            st.success(f"Chaîne d'empreintes intacte – {etat['journal_entrees']} alertes "
                       "enregistrées.")
        else:
            st.error(f"Journal altéré : {etat['journal_erreur']}")
        st.caption("Chaque alerte contient l'empreinte SHA-256 de la précédente : une "
                   "modification après coup casse la chaîne.")
    with droite:
        st.subheader("Intégrité des données")
        if etat["integrite_ok"]:
            st.success("Toutes les données correspondent au manifeste SHA-256.")
        else:
            st.error("Données différentes du manifeste : "
                     + ", ".join(etat["integrite_detail"]))
        st.caption("Vérifié aussi à chaque push par GitHub Actions (workflow « Securite »).")
    st.markdown("Politique de sécurité : `SECURITY.md` · Modèle de menaces : "
                "`docs/modele_menaces.md`")
