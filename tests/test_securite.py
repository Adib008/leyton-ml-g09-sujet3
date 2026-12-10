"""Tests des regles de securite (lancer avec : python -m pytest tests/)."""
import pytest

from src.securite.client_http import ClientCollecte, CollecteRefusee
from src.securite.verifier_donnees import iban_valide, verifier_ligne


class FausseReponse:
    def __init__(self, code=200, texte="", entetes=None):
        self.status_code = code
        self.text = texte
        self.headers = entetes or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def close(self):
        pass


class FausseSession:
    """Session sans reseau : robots.txt interdit /prive/, le reste repond 200."""
    def __init__(self, codes=None):
        self.headers = {}
        self.appels = []
        self.codes = list(codes or [])

    def get(self, url, **options):
        self.appels.append(url)
        if url.endswith("/robots.txt"):
            return FausseReponse(200, "User-agent: *\nDisallow: /prive/")
        code = self.codes.pop(0) if self.codes else 200
        return FausseReponse(code, entetes={"Retry-After": "0"})


def client(codes=None):
    return ClientCollecte(contact="test@exemple.test", pause=0, session=FausseSession(codes))


def test_refuse_http_sans_s():
    with pytest.raises(CollecteRefusee):
        client().get("http://bofip.impots.gouv.fr/bofip/ext/rss.xml")


def test_refuse_domaine_inconnu():
    with pytest.raises(CollecteRefusee):
        client().get("https://exemple-pirate.com/donnees")


def test_respecte_robots_txt():
    with pytest.raises(CollecteRefusee):
        client().get("https://bofip.impots.gouv.fr/prive/page")


def test_user_agent_identifie_le_projet():
    c = client()
    assert "ESISA-Leyton-G09" in c.session.headers["User-Agent"]


def test_reessaie_apres_erreur_503():
    c = client(codes=[503, 200])
    reponse = c.get("https://bofip.impots.gouv.fr/bofip/ext/rss.xml")
    assert reponse.status_code == 200


def test_refuse_reponse_trop_grande():
    reponse = FausseReponse(200, entetes={"Content-Length": str(10 ** 12)})
    with pytest.raises(CollecteRefusee):
        ClientCollecte.verifier_taille(reponse)


def test_detecte_email_reel_mais_pas_fictif():
    assert verifier_ligne("contact: jean.dupont" + "@" + "gmail.com")
    assert not verifier_ligne("consultant.a@exemple.test")


def test_detecte_cle_api():
    assert verifier_ligne('LLM_API_KEY = "sk-' + "a" * 30 + '"')


def test_iban_controle_modulo_97():
    assert iban_valide("FR76 3000 6000 0112 3456 7890 189")
    assert not iban_valide("FR76 3000 6000 0112 3456 7890 180")


def test_pas_de_faux_positif_sur_identifiant_bofip():
    assert not verifier_ligne("BOI-BIC-RICI-10-10-20-40 du 13/08/2025, § 160")


def test_accepte_adresse_institutionnelle_du_bofip():
    assert not verifier_ligne("bureau.b2-dlf@dgfip.finances.gouv.fr")
