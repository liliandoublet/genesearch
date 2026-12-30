"""Types partagés : type de document, page à traiter et contrat des adaptateurs."""

from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class TypeDocument(StrEnum):
    """Type du registre dont la page est extraite."""

    NAISSANCE = "naissance"
    MARIAGE = "mariage"
    DECES = "deces"
    RECENSEMENT = "recensement"
    PAROISSIAL = "paroissial"
    TABLE_DECENNALE = "table_decennale"


class Item(BaseModel):
    """Une page de registre. Sa clé est ``(dept, ark, page)`` : voir RECON.md, §5."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dept: str = Field(pattern=r"^(\d{2,3}|2A|2B)$")
    ark: str = Field(pattern=r"^ark:/\d+/[A-Za-z0-9]+$")
    page: int = Field(ge=1)
    cote: str | None = Field(default=None, min_length=1)
    type: TypeDocument
    source: str = Field(pattern=r"^https://\S+$", description="Permalien de la vue")
    service: str = Field(pattern=r"^https://\S+$", description="Service IIIF de l'image")
    fichier: str = Field(min_length=1, description="Nom de l'image chez l'éditeur")
    licence: str = Field(min_length=1)
    titre: str = ""
    lieu: str = ""
    annee_debut: int | None = None
    annee_fin: int | None = None


class Query(BaseModel):
    """Registres à énumérer, avec une plage de pages facultative (bornes incluses)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    arks: tuple[str, ...] = Field(min_length=1)
    page_min: int = Field(default=1, ge=1)
    page_max: int | None = Field(default=None, ge=1)


class Adapter(Protocol):
    """Contrat figé, identique pour tous les départements.

    Un adaptateur ne fait aucune entrée-sortie réseau lui-même : il passe par le client partagé.
    """

    domain: str

    def enumerate(self, q: Query) -> AsyncIterator[Item]: ...

    def image_url(self, item: Item) -> str: ...

    def parse_meta(self, html: str, url: str) -> Item: ...
