"""Archives d'Alsace, site de Strasbourg (67) : manifestes IIIF de Ligeo.

Particularités vérifiées dans RECON.md, §2 et §5 :

- la cote est vide pour l'état civil annuel, la clé est donc l'ARK ;
- ``info.json`` répond en Image API 3 : la taille s'écrit ``max``, pas ``full`` ;
- ``resource.@id`` passe par ``/data/``, interdit par robots.txt : on utilise le service IIIF ;
- une notice sans images renvoie du HTML en 200 au lieu d'un manifeste.
"""

import json
import logging
import re
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any
from urllib.parse import urlsplit

from core.client import Client
from core.modeles import Item, Query, TypeDocument

journal = logging.getLogger(__name__)

_TYPES_ETAT_CIVIL = {
    "naissances": TypeDocument.NAISSANCE,
    "mariages": TypeDocument.MARIAGE,
    "décès": TypeDocument.DECES,
}
_COTE = re.compile(r"^\d+ ?[A-Z]+ ?\d+.*$")
_PERIODE = re.compile(r"\((\d{4})(?:-(\d{4}))?\)\s*$")


class ManifesteInvalide(Exception):
    """Manifeste absent, incomplet ou d'un type de registre inconnu."""


class BasRhin:
    """Adaptateur conforme à ``core.modeles.Adapter``."""

    domain = "archives67.alsace.eu"
    dept = "67"

    def __init__(self, client: Client) -> None:
        self._client = client

    async def enumerate(self, q: Query) -> AsyncIterator[Item]:
        """Parcourt les pages des registres demandés, un manifeste par registre.

        Les ARK doivent être fournis : aucun moyen autorisé de les lister n'est connu.
        """
        for ark in q.arks:
            reponse = await self._client.get(f"https://{self.domain}/{ark}/manifest")
            if reponse.content.lstrip().startswith(b"<"):
                journal.warning("%s : notice sans images, ignorée", ark)
                continue
            manifeste = reponse.content.decode("utf-8")
            for canvas in _canvas(manifeste):
                numero = _numero(canvas)
                if numero < q.page_min or (q.page_max is not None and numero > q.page_max):
                    continue
                if canvas.get("ligeoRestrictedAccess"):
                    journal.warning("%s page %d : accès restreint, ignorée", ark, numero)
                    continue
                yield self.parse_meta(manifeste, canvas["@id"])

    def image_url(self, item: Item) -> str:
        """Image en pleine résolution, sans passer par les tuiles."""
        return f"{item.service}/full/max/0/default.jpg"

    def parse_meta(self, html: str, url: str) -> Item:
        """Décrit la page dont ``url`` est l'identifiant de canvas dans le manifeste ``html``."""
        manifeste = _charger(html)
        canvas = next((c for c in _canvas(html) if c["@id"] == url), None)
        if canvas is None:
            raise ManifesteInvalide(f"canvas absent du manifeste : {url}")
        try:
            classeur = canvas["ligeoClasseur"]
            service = canvas["images"][0]["resource"]["service"]["@id"]
            source = canvas["ligeoPermalink"]
            titre = manifeste["label"].strip()
            champs = {m["label"]: str(m["value"]) for m in manifeste["metadata"]}
            segments = [s.strip() for s in champs["Contexte"].split(">")]
            ark, fichier = classeur["ark"].lstrip("/"), classeur["strImageBase"]
            cote = classeur["unitid"]
        except (KeyError, IndexError) as erreur:
            raise ManifesteInvalide(f"{url} : champ manquant {erreur}") from erreur
        parties = urlsplit(service)
        if parties.hostname != self.domain or not parties.path.startswith("/iiif/"):
            raise ManifesteInvalide(f"service d'image inattendu : {service}")
        if manifeste.get("license") != "Licence ouverte 2.0 Etalab":
            raise ManifesteInvalide(f"licence inattendue : {manifeste.get('license')!r}")
        periode = _PERIODE.search(titre)
        debut = int(periode[1]) if periode else None
        return Item(
            dept=self.dept,
            ark=ark,
            page=_numero(canvas),
            cote=cote or (segments[-1] if _COTE.match(segments[-1]) else None),
            type=_type(segments, titre),
            source=source,
            service=service,
            fichier=fichier,
            licence="LO-2.0",
            titre=titre,
            lieu=champs.get("Lieu", ""),
            annee_debut=debut,
            annee_fin=int(periode[2]) if periode and periode[2] else debut,
        )


@lru_cache(maxsize=2)
def _charger(texte: str) -> dict[str, Any]:
    try:
        manifeste = json.loads(texte)
    except ValueError as erreur:
        raise ManifesteInvalide("le manifeste n'est pas du JSON") from erreur
    if not isinstance(manifeste, dict) or manifeste.get("@type") != "sc:Manifest":
        raise ManifesteInvalide("ce n'est pas un manifeste IIIF Presentation 2")
    return manifeste


def _canvas(texte: str) -> list[dict[str, Any]]:
    return [c for s in _charger(texte).get("sequences", []) for c in s.get("canvases", [])]


def _numero(canvas: dict[str, Any]) -> int:
    return int(canvas["@id"].rsplit("/", 1)[1])


def _type(segments: list[str], titre: str) -> TypeDocument:
    """Déduit le type du contexte. Le premier segment nomme la commune et cite les deux fonds."""
    fonds = segments[1].lower() if len(segments) > 1 else ""
    if fonds == "registres paroissiaux":
        return TypeDocument.PAROISSIAL
    if fonds == "etat civil":
        texte = " ".join([*segments[2:], titre]).lower()
        if "tables décennales" in texte:
            return TypeDocument.TABLE_DECENNALE
        trouves = {type_ for mot, type_ in _TYPES_ETAT_CIVIL.items() if mot in texte}
        if len(trouves) == 1:
            return trouves.pop()
    raise ManifesteInvalide(f"type de registre inconnu : {' > '.join(segments)} | {titre}")
