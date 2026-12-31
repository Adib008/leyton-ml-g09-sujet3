"""
Tableau de bord du copilote de veille reglementaire (Streamlit).

Lancer en local (depuis la racine du depot) :
    pip install -r requirements.txt
    streamlit run app/tableau_de_bord.py

6 onglets :
  - Agent       : les 4 étapes de l'agent et l'assistant de questions ;
  - Impact et risque : impact en euros par client, risque de contrôle, note client ;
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
import agent  # noqa: E402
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


@st.cache_data(show_spinner="Calcul de l'impact sur le portefeuille…")
def portefeuille():
    return agent.portefeuille()


@st.cache_data
def alertes_en_euros():
    return agent.alertes_chiffrees(portefeuille())


def euros(montant):
    return f"{montant:,.0f} €".replace(",", " ")


def euros_court(montant):
    """Montant court pour les cartes (ex. -4,42 M€) : il tient sur les petits écrans."""
    if abs(montant) >= 1e6:
        return f"{montant / 1e6:.2f} M€".replace(".", ",")
    if abs(montant) >= 1e3:
        return f"{montant / 1e3:.0f} k€"
    return euros(montant)


# ---------------------------------------------------------------- en-tete
st.title("📑 Copilote de veille réglementaire")
st.caption("Projet industriel ESISA × Leyton CognitX – Groupe 09 · Changements de la doctrine "
           "fiscale (BOFiP) sur le CIR, le CII, le CICo et le JEI · Consultants fictifs, "
           "envoi simulé")

tous = changements()
# Calculé hors du cache : le statut suit toujours le dernier fichier du deuxième avis
tous = tous.assign(deuxieme_avis=donnees.deuxieme_avis(tous))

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

(onglet_agent, onglet_impact, onglet_alertes, onglet_consultants, onglet_modele,
 onglet_securite) = st.tabs(["🤖 Agent", "💶 Impact et risque", "🚨 Alertes", "👥 Consultants",
                             "🧠 Modèle", "🔒 Sécurité"])
REFORMES = list(agent.REFORMES)
REFORME_2025 = REFORMES[-1]

# ---------------------------------------------------------------- agent
with onglet_agent:
    clients = portefeuille()
    alertes = alertes_en_euros()
    e = agent.etapes_agent(tous, alertes, clients, REFORME_2025)
    st.subheader("L'agent lit le BOFiP, comprend, calcule et agit")
    etapes = st.columns(4)
    with etapes[0].container(border=True):
        st.markdown("**1 · OBSERVER**")
        st.metric("Changements suivis", f"{e['observer']['changements']:,}".replace(",", " "))
        st.caption(f"{e['observer']['documents']} documents du BOFiP comparés version par version")
    with etapes[1].container(border=True):
        st.markdown("**2 · COMPRENDRE**")
        st.metric("Changements critiques", e["comprendre"]["critiques"])
        st.caption(f"{e['comprendre']['rappel']:.0%} des critiques détectés · F1 macro "
                   f"{e['comprendre']['f1']:.2f} (évaluation à l'aveugle)")
    with etapes[2].container(border=True):
        st.markdown("**3 · CALCULER**")
        st.metric("Loi de finances 2025", euros_court(e["calculer"]["impact"]),
                  help=euros(e["calculer"]["impact"]))
        st.caption(f"Impact sur {e['calculer']['clients_touches']} clients fictifs · "
                   f"{e['calculer']['alertes_chiffrees']} alertes chiffrées en euros")
    with etapes[3].container(border=True):
        st.markdown("**4 · AGIR**")
        st.metric("Clients à risque élevé", e["agir"]["risque_eleve"])
        st.caption(f"{euros(e['agir']['montant_en_jeu'])} déclarés en trop à corriger · "
                   f"{e['agir']['consultants']} consultants prévenus")

    st.markdown("#### Alertes critiques avec leur impact en euros")
    chiffrees = alertes[alertes["chiffre"]]
    st.dataframe(
        chiffrees[["date_new", "doc_id", "actu_titre", "transition", "nb_clients_touches",
                   "impact_total", "client_le_plus_touche", "source_url"]],
        hide_index=True, use_container_width=True, height=320,
        column_config={
            "date_new": "Date", "doc_id": "Document",
            "actu_titre": st.column_config.TextColumn("Réforme", width="large"),
            "transition": "Changement de règles",
            "nb_clients_touches": st.column_config.NumberColumn("Clients touchés"),
            "impact_total": st.column_config.NumberColumn("Impact portefeuille (€)",
                                                          format="%.0f"),
            "client_le_plus_touche": "Client le plus touché",
            "source_url": st.column_config.LinkColumn("BOFiP", display_text="Ouvrir"),
        })
    st.caption("Estimation indicative fondée sur la doctrine publiée (BOFiP). Clients fictifs. "
               "Aucune note n'est envoyée sans la validation d'un consultant.")

    st.markdown("#### 💬 Poser une question à l'agent")
    st.caption("L'assistant répond à partir des résultats du projet, 100 % en local et sans "
               "modèle de langage : il cite toujours sa source et dit quand il ne sait pas.")
    if "conversation" not in st.session_state:
        st.session_state.conversation = []
    exemples = st.columns(2)
    choisie = None
    for n, exemple in enumerate(agent.EXEMPLES_QUESTIONS[:4]):
        colonne = exemples[n % 2]
        if colonne.button(exemple, use_container_width=True):
            choisie = exemple
    with st.form("question", clear_on_submit=True):
        tapee = st.text_input("Votre question", placeholder="Ex. : Donne-moi le détail du client 24")
        envoyee = st.form_submit_button("Demander")
    question = choisie or (tapee if envoyee else None)
    if question:
        st.session_state.conversation.append((question, agent.repondre(question, clients)))
    for q, reponse in reversed(st.session_state.conversation[-5:]):
        with st.chat_message("user"):
            st.write(q)
        with st.chat_message("assistant"):
            st.markdown(reponse["texte"])
            if reponse["tableau"]:
                st.dataframe(reponse["tableau"], hide_index=True, use_container_width=True)
            if reponse["source"]:
                st.caption(f"Source : {reponse['source']}")

# ---------------------------------------------------------------- impact et risque
with onglet_impact:
    clients = portefeuille()
    reforme = st.selectbox("Réforme étudiée", REFORMES, index=len(REFORMES) - 1)
    tableau_impact = agent.tableau_portefeuille(clients, reforme)
    total = tableau_impact["ecart_total"].sum()
    haut = st.columns(3)
    haut[0].metric("Impact sur le portefeuille", euros_court(total), help=euros(total))
    haut[1].metric("Clients touchés", int((tableau_impact["ecart_total"].abs() >= 1).sum()))
    haut[2].metric("Risque de contrôle élevé (déclarations 2025)",
                   int((tableau_impact["risque"] == "Élevé").sum()))
    st.dataframe(
        tableau_impact, hide_index=True, use_container_width=True, height=300,
        column_config={
            "client_id": "Id", "client": "Client (fictif)", "secteur": "Secteur",
            "taille": "Taille", "consultant_id": "Consultant",
            "credit_avant": st.column_config.NumberColumn("Crédit avant (€)", format="%.0f"),
            "credit_apres": st.column_config.NumberColumn("Crédit après (€)", format="%.0f"),
            "ecart_total": st.column_config.NumberColumn("Écart (€)", format="%.0f"),
            "risque": "Risque contrôle",
            "montant_en_jeu": st.column_config.NumberColumn("Déclaré en trop (€)", format="%.0f"),
        })

    choix_client = st.selectbox(
        "Détail d'un client", tableau_impact["client_id"],
        format_func=lambda c: tableau_impact.set_index("client_id").loc[c, "client"])
    d = agent.detail_client(clients, choix_client, reforme)
    r = d["comparaison"]
    cartes = st.columns(3)
    cartes[0].metric("Avant", euros(r["avant"].total))
    cartes[1].metric("Après", euros(r["apres"].total))
    cartes[2].metric("Impact", euros(r["ecart_total"]))
    gauche, droite = st.columns([3, 2])
    with gauche:
        st.markdown("**Assiette du CIR ligne par ligne**")
        st.dataframe(d["lignes"], hide_index=True, use_container_width=True,
                     column_config={c: st.column_config.NumberColumn(c, format="%.0f")
                                    for c in ("Avant", "Après", "Écart")})
    with droite:
        st.markdown(f"**Vérificateur de risque : {d['verification'].risque}**")
        if d["constats"].empty:
            st.success("Aucun point à corriger.")
        else:
            st.dataframe(d["constats"][["Niveau", "Constat", "Montant"]], hide_index=True,
                         use_container_width=True,
                         column_config={"Montant": st.column_config.NumberColumn(format="%.0f")})
        st.download_button("Télécharger la note client (HTML, à exporter en PDF)",
                           d["note_html"].encode("utf-8"),
                           file_name=f"note_{choix_client}.html", mime="text/html")
    st.caption("Déclarations 2025 fictives : un client sur trois reprend le modèle de 2024. "
               "Le consultant relit et valide la note avant tout envoi.")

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
    affichage = choisis.assign(_revoir=choisis["deuxieme_avis"] == "à revoir").sort_values(
        ["_revoir", "date_new", "proba_critique"], ascending=[True, False, False]
    ).drop(columns="_revoir")
    st.dataframe(
        affichage[["date_new", "niveau_predit", "deuxieme_avis", "dispositifs", "doc_id",
                   "titre", "ce_qui_change", "proba_critique", "raison_critique",
                   "source_url"]],
        hide_index=True, use_container_width=True, height=460,
        column_config={
            "date_new": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
            "niveau_predit": st.column_config.TextColumn("Niveau"),
            "deuxieme_avis": st.column_config.TextColumn(
                "2e avis IA", help="Relecture par un modèle de langage (Gemini) : « à revoir » "
                "= désaccord, l'alerte reste visible en priorité basse"),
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
    st.subheader("Deuxième avis d'un modèle de langage (Gemini)")
    st.markdown("Un modèle de langage relit chaque alerte critique avec notre grille. S'il "
                "n'est pas d'accord, l'alerte n'est pas supprimée : elle passe « à revoir ».")
    avis = pd.DataFrame({
        "Approche": ["Modèle Prudent seul", "Prudent + deuxième avis"],
        "F1 macro": ["0,69", "0,80"], "Rappel critique": ["0,86 (18 / 21)", "0,81 (17 / 21)"],
        "Précision critique": ["0,56", "0,85"], "Fausses alertes (sur 60)": [14, 3]})
    st.dataframe(avis, hide_index=True, use_container_width=True)
    st.caption("Mesuré une seule fois sur les 60 lignes de référence. Seuls des textes publics "
               "du BOFiP sont envoyés, jamais de données clients. Détails : "
               "`reports/deuxieme_avis_llm.md`.")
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
