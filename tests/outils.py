"""Doubles de test : réponses programmées et horloge simulée. Aucun accès réseau."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.config import Domaine
from core.modeles import Item

FIXTURES = Path(__file__).parent / "fixtures"
HOTE = "archives67.alsace.eu"
ROBOTS = b"""User-agent: *
Crawl-delay: 5
Disallow: /data/
Disallow: /img/
Disallow: /archive/*/view:*
Disallow: /archive/recherche/*?*
"""
ANUBIS = (
    b"<!doctype html><html><head><title>Making sure you&#39;re not a bot!</title></head></html>"
)
DEFI_ISERE = (
    b"<html><body><script>window.location.href='/redirect_X/';</script>"
    b"<noscript>This website requires JS enabled and cookies</noscript></body></html>"
)
JPEG = b"\xff\xd8\xff" + b"\x00" * 20_000 + b"\xff\xd9"


def domaine(**champs: Any) -> Domaine:
    base = {
        "dept": "67",
        "licence": "LO-2.0",
        "redevance": False,
        "delai": 5.0,
        "gigue": 1.5,
        "adapter": "bas_rhin",
        "actif": True,
    }
    return Domaine.model_validate(base | champs)


def item(page: int = 1, **champs: Any) -> Item:
    base = {
        "dept": "67",
        "ark": "ark:/78665/2023531",
        "page": page,
        "type": "deces",
        "source": f"https://{HOTE}/ark:/78665/2023531/img:FRAD067_0098NUM97001010_{page}",
        "service": f"https://{HOTE}/iiif/x/FRAD067_0098NUM97001010_{page}.jpg",
        "fichier": f"FRAD067_0098NUM97001010_{page}",
        "licence": "LO-2.0",
        "annee_fin": 1810,
    }
    return Item.model_validate(base | champs)


@dataclass
class ReponseBrute:
    status_code: int = 200
    content: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)


class Horloge:
    """Temps simulé : dormir avance l'heure au lieu d'attendre."""

    def __init__(self) -> None:
        self.heure = 1_000_000.0

    def __call__(self) -> float:
        return self.heure

    async def dormir(self, duree: float) -> None:
        self.heure += duree


class FausseSession:
    """Répond selon ``repondre(url)`` et note l'heure, l'URL et les en-têtes de chaque appel."""

    def __init__(self, repondre: Callable[[str], Any], horloge: Horloge) -> None:
        self._repondre = repondre
        self._horloge = horloge
        self.appels: list[tuple[float, str, dict[str, str]]] = []

    async def get(self, url: str, *, headers: dict[str, str], **options: Any) -> ReponseBrute:
        assert options["allow_redirects"] is False
        assert "impersonate" not in options
        self.appels.append((self._horloge(), url, headers))
        reponse = ReponseBrute(content=ROBOTS) if url.endswith("robots.txt") else None
        reponse = self._repondre(url) or reponse
        if isinstance(reponse, Exception):
            raise reponse
        assert reponse is not None, f"requête inattendue : {url}"
        return reponse

    async def close(self) -> None:
        pass

    @property
    def urls(self) -> list[str]:
        return [url for _, url, _ in self.appels]
