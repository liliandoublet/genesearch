"""Fichiers Markdown : un par page, avec un frontmatter YAML complet ou rien."""

from datetime import date
from enum import StrEnum
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, Field

from core.modeles import Item, TypeDocument

COTE_ABSENTE = "non renseignée"

# Délais de diffusion retenus le 17/11/2026 (docs/jalon-0-evaluation.md, §10), en années après
# la clôture du registre. Une table décennale ou un registre paroissial mêle plusieurs types
# d'actes : le délai le plus long s'applique.
DELAIS = {
    TypeDocument.NAISSANCE: 100,
    TypeDocument.MARIAGE: 75,
    TypeDocument.DECES: 25,
    TypeDocument.RECENSEMENT: 100,
    TypeDocument.PAROISSIAL: 100,
    TypeDocument.TABLE_DECENNALE: 100,
}


class Diffusion(StrEnum):
    """Usage permis par le délai du type d'acte."""

    INTERNE = "interne"
    PUBLIABLE = "publiable"


class MdInvalide(Exception):
    """Fichier Markdown sans frontmatter complet et valide."""


def calculer_diffusion(type_: TypeDocument, annee_fin: int | None, jour: date) -> Diffusion:
    """``publiable`` une fois le délai écoulé en années pleines, ``interne`` dans le doute."""
    if annee_fin is not None and jour.year > annee_fin + DELAIS[type_]:
        return Diffusion.PUBLIABLE
    return Diffusion.INTERNE


class Frontmatter(BaseModel):
    """En-tête obligatoire. Tous les champs doivent être présents et remplis."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cote: str = Field(min_length=1)
    ark: str = Field(pattern=r"^ark:/\d+/[A-Za-z0-9]+$")
    dept: str = Field(min_length=2)
    type: TypeDocument
    page: int = Field(ge=1)
    source: str = Field(pattern=r"^https://\S+$")
    licence: str = Field(min_length=1)
    capture: date
    moteur: str = Field(min_length=1)
    modele: str = Field(min_length=1)
    confiance: float = Field(ge=0.0, le=1.0)
    diffusion: Diffusion

    @classmethod
    def depuis(
        cls, item: Item, *, capture: date, moteur: str, modele: str, confiance: float
    ) -> Self:
        """Compose l'en-tête d'une page à partir de son item et du résultat de l'OCR."""
        return cls(
            cote=item.cote or COTE_ABSENTE,
            ark=item.ark,
            dept=item.dept,
            type=item.type,
            page=item.page,
            source=item.source,
            licence=item.licence,
            capture=capture,
            moteur=moteur,
            modele=modele,
            confiance=round(confiance, 4),
            diffusion=calculer_diffusion(item.type, item.annee_fin, capture),
        )


def composer(entete: Frontmatter, texte: str) -> bytes:
    """Sérialise la page, puis la relit : un fichier illisible n'est jamais produit."""
    champs = entete.model_dump(mode="json") | {"capture": entete.capture}
    yaml_ = yaml.safe_dump(champs, allow_unicode=True, sort_keys=False)
    contenu = f"---\n{yaml_}---\n\n{texte.strip()}\n".encode()
    if lire(contenu)[0] != entete:
        raise MdInvalide("le frontmatter relu diffère de celui écrit")
    return contenu


def lire(contenu: bytes) -> tuple[Frontmatter, str]:
    """Sépare et valide le frontmatter. Lève ``MdInvalide`` s'il est incomplet."""
    try:
        texte = contenu.decode("utf-8")
        if not texte.startswith("---\n"):
            raise MdInvalide("frontmatter absent")
        yaml_, separateur, corps = texte[4:].partition("\n---\n")
        if not separateur:
            raise MdInvalide("frontmatter non fermé")
        return Frontmatter.model_validate(yaml.safe_load(yaml_)), corps.strip()
    except (UnicodeDecodeError, yaml.YAMLError, ValueError) as erreur:
        raise MdInvalide(str(erreur)) from erreur
