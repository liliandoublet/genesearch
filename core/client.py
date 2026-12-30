"""Client HTTP unique du projet. Aucune requête ne part d'ailleurs.

Le robot s'annonce sous son vrai nom : pas d'imitation de navigateur. Chaque requête passe,
dans l'ordre, par la configuration du domaine, robots.txt, le seau à jetons, puis la détection
des blocages. Un seul appel à la fois par domaine.
"""

import asyncio
import logging
import random
import sqlite3
import time
from collections.abc import Awaitable, Callable, Mapping
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self
from urllib.parse import urljoin, urlsplit

from curl_cffi import CurlError
from curl_cffi.requests import AsyncSession

from core.antibot import Blocked, RateLimited, is_blocked
from core.config import Domaine, exiger_domaine
from core.robots import CacheRobots, InterditParRobots

journal = logging.getLogger("genesearch.client")

USER_AGENT = "genesearch/0.1 (robot de recherche genealogique, usage interne)"
ESSAIS = 4
RECUL_INITIAL = 10.0
ATTENTE_MAX = 600.0
REDIRECTIONS_MAX = 3
DELAI_REPONSE = 90.0


class ErreurHttp(Exception):
    """Réponse inattendue ou réseau en échec après plusieurs essais."""


@dataclass(frozen=True)
class Reponse:
    """Réponse complète, en mémoire."""

    url: str
    status: int
    headers: Mapping[str, str]
    content: bytes


class SeauJetons:
    """Seau d'un jeton par domaine, partagé entre processus et conservé sur disque.

    L'heure du prochain départ est enregistrée avant la requête : après un ``kill -9`` et une
    relance immédiate, le délai du site reste respecté.
    """

    def __init__(self, chemin: Path, horloge: Callable[[], float] = time.time) -> None:
        self._chemin = chemin
        self._horloge = horloge
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connexion()) as base:
            base.execute(
                "CREATE TABLE IF NOT EXISTS seau"
                " (domaine TEXT PRIMARY KEY, prochain REAL NOT NULL) STRICT"
            )

    def _connexion(self) -> sqlite3.Connection:
        return sqlite3.connect(self._chemin, timeout=30, isolation_level=None)

    def reserver(self, domaine: str, intervalle: float) -> float:
        """Réserve le prochain départ et renvoie l'attente en secondes avant de partir."""
        with closing(self._connexion()) as base:
            base.execute("BEGIN IMMEDIATE")
            maintenant = self._horloge()
            ligne = base.execute(
                "SELECT prochain FROM seau WHERE domaine = ?", (domaine,)
            ).fetchone()
            depart = max(maintenant, ligne[0]) if ligne else maintenant
            base.execute(
                "INSERT INTO seau VALUES (?, ?)"
                " ON CONFLICT (domaine) DO UPDATE SET prochain = excluded.prochain",
                (domaine, depart + intervalle),
            )
            base.execute("COMMIT")
        return depart - maintenant

    def repousser(self, domaine: str, duree: float) -> None:
        """Interdit tout départ vers ce domaine pendant ``duree`` secondes."""
        with closing(self._connexion()) as base:
            base.execute(
                "UPDATE seau SET prochain = max(prochain, ?) WHERE domaine = ?",
                (self._horloge() + duree, domaine),
            )


class Client:
    """Accès réseau partagé par tous les adaptateurs. S'utilise avec ``async with``."""

    def __init__(
        self,
        domaines: dict[str, Domaine],
        dossier: Path,
        *,
        session: Any = None,
        dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
        horloge: Callable[[], float] = time.time,
    ) -> None:
        self._domaines = domaines
        self._session = session
        self._dormir = dormir
        self._seau = SeauJetons(dossier / "debit.db", horloge)
        self._journal = dossier / "blocks.log"
        self._robots = CacheRobots(self._telecharger_robots)
        self._verrous: dict[str, asyncio.Lock] = {}
        self._bloques: dict[str, str] = {}

    async def __aenter__(self) -> Self:
        if self._session is None:
            self._session = AsyncSession()
        return self

    async def __aexit__(
        self,
        type_erreur: type[BaseException] | None,
        erreur: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        await self._session.close()

    async def get(self, url: str) -> Reponse:
        """Télécharge ``url``. Lève une exception pour toute réponse autre que 200."""
        for _ in range(REDIRECTIONS_MAX + 1):
            hote, racine = _decouper(url)
            domaine = exiger_domaine(self._domaines, hote)
            async with self._verrous.setdefault(hote, asyncio.Lock()):
                if motif := self._bloques.get(hote):
                    raise Blocked(f"{hote} : {motif} (domaine déjà bloqué)")
                regles = await self._robots.regles(racine)
                if not regles.autorise(url):
                    raise InterditParRobots(url)
                delai = max(domaine.delai, regles.crawl_delay or 0.0)
                reponse = await self._essayer(url, hote, delai, domaine.gigue)
            if reponse.status == 200:
                return reponse
            suite = reponse.headers.get("location")
            if reponse.status not in (301, 302, 303, 307, 308) or not suite:
                raise ErreurHttp(f"HTTP {reponse.status} : {url}")
            url = urljoin(url, suite)
        raise ErreurHttp(f"trop de redirections : {url}")

    async def _telecharger_robots(self, url: str) -> tuple[int, bytes]:
        hote, _ = _decouper(url)
        domaine = exiger_domaine(self._domaines, hote)
        reponse = await self._essayer(url, hote, domaine.delai, domaine.gigue)
        return reponse.status, reponse.content

    async def _essayer(self, url: str, hote: str, delai: float, gigue: float) -> Reponse:
        """Envoie la requête, avec recul exponentiel sur panne ou limitation de débit."""
        echec: Exception = ErreurHttp(url)
        for essai in range(ESSAIS):
            await self._dormir(self._seau.reserver(hote, delai + random.uniform(0.0, gigue)))
            recul = RECUL_INITIAL * 2**essai
            try:
                return await self._envoyer(url, hote)
            except RateLimited as erreur:
                echec = erreur
                recul = max(recul, erreur.attente or 0.0)
                if recul > ATTENTE_MAX:
                    self._seau.repousser(hote, recul)
                    raise
            except (CurlError, ErreurHttp) as erreur:
                echec = erreur
            self._seau.repousser(hote, recul)
        if isinstance(echec, CurlError):
            raise ErreurHttp(f"{url} : {echec}") from echec
        raise echec

    async def _envoyer(self, url: str, hote: str) -> Reponse:
        journal.info("GET %s", url)
        brute = await self._session.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=DELAI_REPONSE,
            allow_redirects=False,
        )
        entetes = {str(cle).lower(): str(valeur) for cle, valeur in brute.headers.items()}
        reponse = Reponse(url, brute.status_code, entetes, brute.content)
        if motif := is_blocked(reponse.status, entetes, reponse.content):
            self._journaliser(hote, reponse.status, motif, url)
            self._bloques[hote] = motif
            raise Blocked(f"{url} : {motif}")
        if reponse.status in (429, 503):
            self._journaliser(hote, reponse.status, "débit limité", url)
            attente = _attente_demandee(entetes.get("retry-after"))
            raise RateLimited(f"HTTP {reponse.status} : {url}", attente)
        if reponse.status >= 500:
            raise ErreurHttp(f"HTTP {reponse.status} : {url}")
        return reponse

    def _journaliser(self, hote: str, status: int, motif: str, url: str) -> None:
        horodatage = datetime.now(UTC).isoformat(timespec="seconds")
        with self._journal.open("a", encoding="utf-8") as journal:
            journal.write(f"{horodatage}\t{hote}\t{status}\t{motif}\t{url}\n")


def _decouper(url: str) -> tuple[str, str]:
    parties = urlsplit(url)
    if parties.scheme != "https" or not parties.hostname or parties.port not in (None, 443):
        raise ErreurHttp(f"seul HTTPS sur le port standard est accepté : {url}")
    return parties.hostname, f"https://{parties.hostname}"


def _attente_demandee(valeur: str | None) -> float | None:
    """Interprète ``Retry-After`` : un nombre de secondes ou une date HTTP."""
    if not valeur:
        return None
    if valeur.strip().isdigit():
        return float(valeur)
    try:
        return max(0.0, (parsedate_to_datetime(valeur) - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError):
        return None
