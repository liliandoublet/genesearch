"""Lecture de robots.txt (RFC 9309), jokers ``*`` et ``$`` compris.

``urllib.robotparser`` ne gère pas les jokers, que le Bas-Rhin utilise
(``Disallow: /archive/*/view:*``).
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from time import monotonic
from urllib.parse import urlsplit

AGENT = "genesearch"
DUREE_CACHE = 24 * 3600.0


class InterditParRobots(Exception):
    """L'URL est interdite par le robots.txt du site, ou ce fichier est illisible."""


@dataclass(frozen=True)
class Regles:
    """Règles applicables à un robot : ``(autorisé, motif)`` et délai demandé."""

    regles: tuple[tuple[bool, str], ...] = ()
    crawl_delay: float | None = None

    def autorise(self, url: str) -> bool:
        """La règle au motif le plus long l'emporte ; à égalité, ``Allow`` gagne."""
        parties = urlsplit(url)
        chemin = (parties.path or "/") + (f"?{parties.query}" if parties.query else "")
        candidates = [
            (len(motif), autorise)
            for autorise, motif in self.regles
            if _expression(motif).match(chemin)
        ]
        return max(candidates)[1] if candidates else True


def _expression(motif: str) -> re.Pattern[str]:
    ancre = motif.endswith("$")
    corps = ".*".join(re.escape(partie) for partie in motif.removesuffix("$").split("*"))
    return re.compile(corps + ("$" if ancre else ""))


@dataclass
class _Groupe:
    agents: list[str] = field(default_factory=list)
    regles: list[tuple[bool, str]] = field(default_factory=list)
    crawl_delay: float | None = None
    ouvert: bool = True  # on accepte encore des lignes User-agent


def analyser(texte: str, agent: str = AGENT) -> Regles:
    """Extrait les règles du groupe nommant ``agent``, sinon celles du groupe ``*``."""
    groupes: list[_Groupe] = []
    for ligne in texte.lstrip("\ufeff").splitlines():
        cle, separateur, valeur = ligne.split("#", 1)[0].partition(":")
        if not separateur:
            continue
        cle, valeur = cle.strip().lower(), valeur.strip()
        if cle == "user-agent":
            if not groupes or not groupes[-1].ouvert:
                groupes.append(_Groupe())
            groupes[-1].agents.append(valeur.lower())
        elif groupes and cle in ("allow", "disallow", "crawl-delay"):
            groupes[-1].ouvert = False
            if cle == "crawl-delay":
                try:
                    groupes[-1].crawl_delay = float(valeur)
                except ValueError as erreur:
                    raise InterditParRobots(f"Crawl-delay illisible : {valeur!r}") from erreur
            elif valeur:
                groupes[-1].regles.append((cle == "allow", valeur))
    retenus = [g for g in groupes if agent.lower() in g.agents] or [
        g for g in groupes if "*" in g.agents
    ]
    delais = [g.crawl_delay for g in retenus if g.crawl_delay is not None]
    return Regles(
        regles=tuple(regle for g in retenus for regle in g.regles),
        crawl_delay=max(delais, default=None),
    )


class CacheRobots:
    """Garde les règles de chaque domaine pendant 24 heures."""

    def __init__(self, telecharger: Callable[[str], Awaitable[tuple[int, bytes]]]) -> None:
        self._telecharger = telecharger
        self._cache: dict[str, tuple[float, Regles]] = {}

    async def regles(self, racine: str) -> Regles:
        """Renvoie les règles du site ``racine`` (``https://domaine``)."""
        en_cache = self._cache.get(racine)
        if en_cache and monotonic() - en_cache[0] < DUREE_CACHE:
            return en_cache[1]
        status, corps = await self._telecharger(f"{racine}/robots.txt")
        if status in (404, 410):
            regles = Regles()
        elif status != 200 or corps.lstrip().startswith(b"<"):
            raise InterditParRobots(f"{racine}/robots.txt illisible (HTTP {status})")
        else:
            regles = analyser(corps.decode("utf-8", errors="replace"))
        self._cache[racine] = (monotonic(), regles)
        return regles
