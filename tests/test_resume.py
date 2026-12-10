"""Tests du resume periodique (extraction de la phrase cle)."""
from src.routage.resume_hebdomadaire import couper, phrase_cle


def test_choisit_la_phrase_avec_un_taux():
    diff = ("+ La présente section traite des modalités de calcul du crédit d'impôt.\n"
            "+ Le taux du crédit d'impôt est porté de 20 % à 30 % pour les dépenses de 2025.\n"
            "- Ancienne phrase supprimée sans importance particulière ici.")
    assert "30 %" in phrase_cle(diff)


def test_ignore_les_lignes_de_sommaire():
    diff = ("+ Aux termes de l'article 87 du CGI, toute personne versant des salaires est "
            "tenue de souscrire une déclaration.\n"
            "+ des obligations déclaratives et des sanctions (sous-section 3, BOI-BIC-DECLA-30).")
    assert phrase_cle(diff).startswith("Aux termes")


def test_passage_supprime_si_rien_n_est_ajoute():
    diff = "- Les dépenses de brevets sont retenues dans la base du crédit d'impôt recherche."
    assert phrase_cle(diff).startswith("Passage supprimé : ")


def test_changement_de_forme():
    assert phrase_cle("+ cf. § 10\n- voir § 20") .startswith("Changement de forme")


def test_coupe_les_phrases_longues_sur_un_mot():
    phrase = couper("mot " * 200)
    assert phrase.endswith("[…]") and len(phrase) <= 290
