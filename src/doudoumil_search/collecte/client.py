"""Client HTTP qui respecte le site : robots.txt, rythme lent, arrêt au premier refus.

Il ne contourne aucune protection. Une redirection, un code 401, 403, 429 ou 503, ou une page
HTML à la place du contenu attendu (défi anti-robot) arrête la collecte.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from email.message import Message
from typing import Final
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from doudoumil_search.collecte.manifeste import hote

NOM_ROBOT: Final = "doudoumil-search"
INTERVALLE_MIN_S: Final = 5.0
CODES_REFUS: Final = frozenset({401, 403, 429, 503})
DELAI_REPONSE_S: Final = 60


class AccesRefuse(PermissionError):
    """Le site ne veut pas de cette requête : il faut s'arrêter, pas insister."""


class ReponseInattendue(RuntimeError):
    """Réponse en erreur, sans être un refus explicite."""


@dataclass(frozen=True)
class Reponse:
    code: int
    type_contenu: str
    corps: bytes


Ouvreur = Callable[[Request], Reponse]


class _SansRedirection(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None  # urllib lève alors HTTPError avec le code 3xx


_ouvreur = build_opener(_SansRedirection)


def _ouvrir(requete: Request) -> Reponse:
    try:
        with _ouvreur.open(requete, timeout=DELAI_REPONSE_S) as reponse:
            return Reponse(reponse.status, reponse.headers.get_content_type(), reponse.read())
    except HTTPError as erreur:
        with erreur:
            return Reponse(erreur.code, erreur.headers.get_content_type(), b"")


class Client:
    """Client limité à un seul site."""

    def __init__(
        self,
        site: str,
        *,
        contact: str | None = None,
        intervalle_s: float = INTERVALLE_MIN_S,
        ouvrir: Ouvreur = _ouvrir,
        horloge: Callable[[], float] = time.monotonic,
        attendre: Callable[[float], None] = time.sleep,
    ) -> None:
        self.site = site
        self.intervalle_s = max(intervalle_s, INTERVALLE_MIN_S)
        self._agent = f"{NOM_ROBOT}/0.1" + (f" (contact: {contact})" if contact else "")
        self._ouvrir = ouvrir
        self._horloge = horloge
        self._attendre = attendre
        self._derniere: float | None = None
        self._robots: RobotFileParser | None = None

    def lire(self, url: str, type_attendu: str) -> bytes:
        """Contenu de ``url``, si robots.txt l'autorise et si le type est celui attendu."""
        if not url.startswith("https://") or hote(url) != self.site:
            raise AccesRefuse(f"{url} : hors du site {self.site}")
        if not self._regles().can_fetch(NOM_ROBOT, url):
            raise AccesRefuse(f"{url} : interdit par robots.txt")
        reponse = self._requete(url)
        if reponse.type_contenu == "text/html":
            raise AccesRefuse(f"{url} : page HTML reçue, sans doute une protection anti-robot")
        if reponse.code != 200:
            raise ReponseInattendue(f"{url} : code {reponse.code}")
        if reponse.type_contenu != type_attendu:
            raise ReponseInattendue(
                f"{url} : {reponse.type_contenu} reçu au lieu de {type_attendu}"
            )
        return reponse.corps

    def _regles(self) -> RobotFileParser:
        """Règles de robots.txt, lues une fois ; leur délai s'impose s'il est plus long."""
        if self._robots is None:
            url = f"https://{self.site}/robots.txt"
            reponse = self._requete(url)
            regles = RobotFileParser(url)
            if reponse.code == 200 and reponse.type_contenu == "text/plain":
                regles.parse(reponse.corps.decode("utf-8", errors="replace").splitlines())
            elif reponse.code == 404:
                regles.parse([])
            else:
                raise AccesRefuse(f"{url} illisible (code {reponse.code}) : règles inconnues")
            delai = regles.crawl_delay(NOM_ROBOT)
            if delai is not None:
                self.intervalle_s = max(self.intervalle_s, float(delai))
            self._robots = regles
        return self._robots

    def _requete(self, url: str) -> Reponse:
        if self._derniere is not None:
            reste = self._derniere + self.intervalle_s - self._horloge()
            if reste > 0:
                self._attendre(reste)
        try:
            reponse = self._ouvrir(Request(url, headers={"User-Agent": self._agent}))
        finally:
            self._derniere = self._horloge()
        if reponse.code in CODES_REFUS or 300 <= reponse.code < 400:
            raise AccesRefuse(f"{url} : refusé par le site (code {reponse.code})")
        return reponse
