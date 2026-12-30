"""Lecture d'un manifeste IIIF Presentation 2 : le registre et la liste de ses vues.

Structure vérifiée le 30/12/2026 sur un registre réel d'archives67.alsace.eu (logiciel Ligeo).
Le lien permanent d'une vue est dans le champ ``ligeoPermalink``, propre à ce logiciel : un
manifeste qui ne le fournit pas est refusé, car un acte doit toujours garder un lien
vérifiable vers sa vue.
"""

from typing import Any
from urllib.parse import urlsplit

from pydantic import Field

from doudoumil_search.pivot import _ModelePivot
from doudoumil_search.registre import TexteNonVide, UrlHttps


class ManifesteInvalide(ValueError):
    """Le manifeste ne permet pas de relier chaque vue à sa source."""


class Vue(_ModelePivot):
    """Vue d'un registre numérisé."""

    numero: int = Field(ge=1, description="Position de la vue dans le registre, à partir de 1")
    url_vue: UrlHttps = Field(description="Lien permanent vers la vue sur le site officiel")
    url_service: UrlHttps = Field(description="Adresse du service IIIF Image de la vue")
    largeur: int = Field(ge=1)
    hauteur: int = Field(ge=1)
    acces_restreint: bool = False

    @property
    def url_image(self) -> str:
        """Image entière, dans la plus grande taille servie par le site."""
        return f"{self.url_service}/full/max/0/default.jpg"


class Registre(_ModelePivot):
    """Registre décrit par un manifeste."""

    url_manifeste: UrlHttps
    url_registre: UrlHttps
    titre: TexteNonVide
    attribution: TexteNonVide
    licence: TexteNonVide
    metadonnees: dict[str, str]
    vues: tuple[Vue, ...] = Field(min_length=1)


def hote(url: str) -> str:
    """Hôte d'une adresse, en minuscules."""
    return (urlsplit(url).hostname or "").lower()


def lire_manifeste(manifeste: dict[str, Any], url_manifeste: str) -> Registre:
    """Construit le registre à partir du JSON du manifeste.

    Raises:
        ManifesteInvalide: champ absent, lien permanent manquant, ou vue hébergée ailleurs que
            sur le site du registre.
    """
    try:
        registre = Registre(
            url_manifeste=url_manifeste,
            url_registre=manifeste["related"],
            titre=manifeste["label"].strip(),
            attribution=manifeste["attribution"],
            licence=manifeste["license"],
            metadonnees={m["label"]: m["value"] for m in manifeste.get("metadata", [])},
            vues=tuple(
                _lire_vue(numero, toile)
                for numero, toile in enumerate(manifeste["sequences"][0]["canvases"], start=1)
            ),
        )
    except (KeyError, IndexError, TypeError, AttributeError, ValueError) as erreur:
        raise ManifesteInvalide(f"{url_manifeste} : {erreur!r}") from erreur

    site = hote(url_manifeste)
    adresses = [registre.url_registre]
    for vue in registre.vues:
        adresses += [vue.url_vue, vue.url_service]
    for adresse in adresses:
        if hote(adresse) != site:
            raise ManifesteInvalide(f"{adresse} n'est pas hébergé sur {site}")
    return registre


def _lire_vue(numero: int, toile: dict[str, Any]) -> Vue:
    return Vue(
        numero=numero,
        url_vue=toile["ligeoPermalink"],
        url_service=toile["images"][0]["resource"]["service"]["@id"].rstrip("/"),
        largeur=toile["width"],
        hauteur=toile["height"],
        acces_restreint=toile.get("ligeoRestrictedAccess", False),
    )
