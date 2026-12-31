"""
Client HTTP "responsable" pour la collecte des sources officielles.

Pourquoi : la veille interroge des sites publics (BOFiP, data.economie.gouv.fr,
Legifrance). Une collecte mal faite peut surcharger le site, etre bloquee,
ou telecharger un contenu non voulu. Ce module applique les regles suivantes :

1. Liste blanche de domaines : on ne contacte que les sources prevues.
2. HTTPS obligatoire.
3. User-Agent clair qui dit qui collecte et pourquoi.
4. Respect du fichier robots.txt de chaque site.
5. Pause minimale entre deux requetes vers le meme site (rate limiting).
6. Timeout sur chaque requete et nouvelles tentatives limitees en cas
   d'erreur 429 / 5xx (avec respect de l'en-tete Retry-After).
7. Taille maximale de reponse, pour eviter de remplir le disque.

Utilisation :
    from src.securite.client_http import ClientCollecte
    client = ClientCollecte()
    reponse = client.get("https://bofip.impots.gouv.fr/bofip/ext/rss.xml")
"""
import os
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

DOMAINES_AUTORISES = {
    "bofip.impots.gouv.fr",
    "data.economie.gouv.fr",
    "www.legifrance.gouv.fr",
    "www.impots.gouv.fr",
}

USER_AGENT = (
    "ESISA-Leyton-G09-Veille/1.0 (projet etudiant de veille reglementaire; "
    "contact: {contact})"
)

PAUSE_MIN_SECONDES = 1.0      # au moins 1 s entre deux requetes vers un meme site
TIMEOUT_SECONDES = 30
NB_TENTATIVES_MAX = 3
TAILLE_MAX_OCTETS = 300 * 1024 * 1024   # 300 Mo (le stock BOFiP fait environ 233 Mo)
CODES_A_REESSAYER = {429, 500, 502, 503, 504}


class CollecteRefusee(Exception):
    """La requete est refusee par une regle de securite du client."""


class ClientCollecte:
    def __init__(self, contact=None, pause=PAUSE_MIN_SECONDES, session=None):
        contact = contact or os.environ.get("CONTACT_COLLECTE", "non renseigne")
        self.pause = pause
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT.format(contact=contact)
        self._derniere_requete = {}   # domaine -> heure de la derniere requete
        self._robots = {}             # domaine -> RobotFileParser (ou None)

    # --- verifications avant la requete ------------------------------------
    def verifier_url(self, url):
        morceaux = urlparse(url)
        if morceaux.scheme != "https":
            raise CollecteRefusee(f"HTTPS obligatoire : {url}")
        if morceaux.hostname not in DOMAINES_AUTORISES:
            raise CollecteRefusee(f"Domaine non autorise : {morceaux.hostname}")
        if not self.autorise_par_robots(url):
            raise CollecteRefusee(f"Interdit par robots.txt : {url}")
        return morceaux.hostname

    def autorise_par_robots(self, url):
        domaine = urlparse(url).hostname
        if domaine not in self._robots:
            parseur = RobotFileParser()
            try:
                self.attendre_si_besoin(domaine)
                reponse = self.session.get(f"https://{domaine}/robots.txt", allow_redirects=False,
                                           timeout=TIMEOUT_SECONDES)
                if reponse.status_code == 200:
                    parseur.parse(reponse.text.splitlines())
                elif reponse.status_code in (404, 410):
                    parseur = None
                else:
                    raise CollecteRefusee("Impossible de vérifier robots.txt")
            except requests.RequestException as erreur:
                raise CollecteRefusee("robots.txt indisponible") from erreur
            self._robots[domaine] = parseur
        parseur = self._robots[domaine]
        if parseur is None:
            return True
        return parseur.can_fetch(self.session.headers["User-Agent"], url)

    def attendre_si_besoin(self, domaine):
        derniere = self._derniere_requete.get(domaine)
        if derniere is not None:
            reste = self.pause - (time.monotonic() - derniere)
            if reste > 0:
                time.sleep(reste)
        self._derniere_requete[domaine] = time.monotonic()

    # --- requete -----------------------------------------------------------
    def get(self, url, **options):
        domaine = self.verifier_url(url)
        options.setdefault("timeout", TIMEOUT_SECONDES)
        options["allow_redirects"] = False
        for tentative in range(1, NB_TENTATIVES_MAX + 1):
            self.attendre_si_besoin(domaine)
            reponse = self.session.get(url, stream=True, **options)
            if 300 <= reponse.status_code < 400:
                reponse.close()
                raise CollecteRefusee("Redirection refusée. Vérifier la nouvelle URL.")
            if reponse.status_code not in CODES_A_REESSAYER or tentative == NB_TENTATIVES_MAX:
                break
            attente = reponse.headers.get("Retry-After", "")
            reponse.close()
            time.sleep(int(attente) if attente.isdigit() else 2 ** tentative)
        reponse.raise_for_status()
        self.verifier_taille(reponse)
        return reponse

    @staticmethod
    def verifier_taille(reponse):
        taille = reponse.headers.get("Content-Length")
        if taille and taille.isdigit() and int(taille) > TAILLE_MAX_OCTETS:
            reponse.close()
            raise CollecteRefusee(f"Reponse trop grande : {int(taille)} octets")

    def telecharger(self, url, chemin):
        """Telecharge un fichier par morceaux en controlant la taille reelle."""
        reponse = self.get(url)
        total = 0
        with open(chemin, "wb") as fichier:
            for morceau in reponse.iter_content(chunk_size=1024 * 1024):
                total += len(morceau)
                if total > TAILLE_MAX_OCTETS:
                    reponse.close()
                    fichier.close()
                    os.remove(chemin)
                    raise CollecteRefusee("Telechargement arrete : taille maximale depassee")
                fichier.write(morceau)
        return total
