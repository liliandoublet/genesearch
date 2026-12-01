"""Registre des sources et modèle relationnel des actes issus des archives en ligne.

Un *groupe d'archives* est un registre publié par un service d'archives : une cote, une
période, un nombre de vues et les conditions de réutilisation consultées. Un *acte* est une
zone d'une vue de ce registre et garde le lien direct vers cette vue sur le site officiel.
Les *mentions* sont les personnes citées dans l'acte. Une *personne candidate* regroupe les
mentions qui désignent probablement la même personne ; chaque rattachement est une
proposition notée que l'utilisateur valide ou rejette.

Ces modèles valident chaque enregistrement isolément. Les règles qui portent sur deux tables
(vue comprise dans le registre, vue hébergée sur le même site que le registre) sont imposées
par la base : voir ``sql/schema.sql``.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from doudoumil_search.pivot import (
    CodeInsee,
    Departement,
    Identifiant,
    Role,
    TypeActe,
    _exiger_fuseau,
    _ModelePivot,
)

# Lien vers une page officielle : HTTPS obligatoire, aucun espace.
UrlHttps = Annotated[str, StringConstraints(pattern=r"^https://[^\s/]+(/\S*)?$")]

# Texte obligatoire : au moins un caractère autre qu'un blanc.
TexteNonVide = Annotated[str, StringConstraints(pattern=r"^\s*\S")]

Confiance = Annotated[float, Field(ge=0.0, le=1.0)]


class Langue(StrEnum):
    """Langue de rédaction de l'acte (code ISO 639-1)."""

    FR = "fr"
    DE = "de"
    LA = "la"


class StatutLien(StrEnum):
    """Décision de l'utilisateur sur le rattachement d'une mention à une personne."""

    PROPOSE = "propose"
    VALIDE = "valide"
    REJETE = "rejete"


class GroupeArchives(_ModelePivot):
    """Registre publié en ligne par un service d'archives."""

    groupe_id: Identifiant
    depot: TexteNonVide = Field(
        description="Service et site, ex. « Archives d'Alsace, site de Colmar »"
    )
    departement: Departement
    commune_code_insee: CodeInsee | None = None
    commune_label: TexteNonVide
    types_actes: frozenset[TypeActe] = Field(
        min_length=1,
        description="Types d'actes du registre ; les registres paroissiaux en mêlent souvent trois",
    )
    annee_debut: int = Field(ge=1500, le=2100)
    annee_fin: int = Field(ge=1500, le=2100)
    cote: TexteNonVide
    nombre_vues: int = Field(ge=1)
    url_registre: UrlHttps = Field(description="Page du registre sur le site officiel")
    url_licence: UrlHttps
    licence_consultee_le: date
    mention_paternite: TexteNonVide = Field(description="Mention exigée par la licence")

    @model_validator(mode="after")
    def _verifier_periode(self) -> Self:
        if self.annee_debut > self.annee_fin:
            raise ValueError("annee_debut doit être antérieure ou égale à annee_fin")
        return self


class ActeArchive(_ModelePivot):
    """Acte repéré sur une vue d'un registre.

    La zone est exprimée en pixels de l'image en pleine résolution, comme une région IIIF
    (``x,y,largeur,hauteur``), pour pouvoir réafficher l'acte depuis le site officiel.
    """

    acte_id: Identifiant
    groupe_id: Identifiant
    numero_vue: int = Field(ge=1)
    url_vue: UrlHttps = Field(description="Lien direct vers la vue sur le site officiel")
    zone_x: int = Field(ge=0)
    zone_y: int = Field(ge=0)
    zone_largeur: int = Field(ge=1)
    zone_hauteur: int = Field(ge=1)
    type: TypeActe
    annee: int = Field(ge=1500, le=2100)
    date_acte: date | None = None
    lieu_code_insee: CodeInsee | None = None
    lieu_label: str | None = None
    langue: Langue

    @model_validator(mode="after")
    def _verifier_annee(self) -> Self:
        if self.date_acte is not None and self.date_acte.year != self.annee:
            raise ValueError("date_acte doit tomber dans l'année annee")
        return self


class MentionArchive(_ModelePivot):
    """Personne citée dans un acte d'archive."""

    mention_id: Identifiant
    acte_id: Identifiant
    role: Role
    nom_brut: str | None = None
    nom_norm: str | None = None
    prenoms_bruts: str | None = None
    prenoms_norm: str | None = None
    age: int | None = Field(default=None, ge=0, le=130, description="Âge en années révolues")
    profession: str | None = None
    confiance: Confiance = Field(description="Fiabilité estimée de la transcription")


class PersonneCandidate(_ModelePivot):
    """Regroupement de mentions qui désignent probablement la même personne."""

    personne_id: Identifiant
    libelle: TexteNonVide = Field(description="Nom et prénoms affichés, ex. « SCHMITT Joseph »")


class LienMentionPersonne(_ModelePivot):
    """Rattachement proposé d'une mention à une personne candidate.

    Un lien reste ``propose`` tant que l'utilisateur ne l'a pas tranché ; la date de décision
    est renseignée si et seulement si le lien est validé ou rejeté.
    """

    mention_id: Identifiant
    personne_id: Identifiant
    score: Confiance
    statut: StatutLien = StatutLien.PROPOSE
    decide_le: Annotated[datetime, AfterValidator(_exiger_fuseau)] | None = None

    @model_validator(mode="after")
    def _verifier_decision(self) -> Self:
        if (self.statut is StatutLien.PROPOSE) != (self.decide_le is None):
            raise ValueError("decide_le est requis pour un lien validé ou rejeté, et seulement")
        return self
