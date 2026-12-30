"""Lecture de ``config/domains.yaml`` et refus des domaines non autorisés."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

CHEMIN_DOMAINES = Path(__file__).parent.parent / "config" / "domains.yaml"


class DomaineRefuse(Exception):
    """Domaine absent de la configuration, inactif ou sous licence inconnue."""


class Domaine(BaseModel):
    """Conditions d'accès à un domaine."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dept: str
    licence: str = Field(min_length=1)
    redevance: bool
    delai: float = Field(ge=1.0)
    gigue: float = Field(default=0.0, ge=0.0)
    adapter: str
    actif: bool


def charger_domaines(chemin: Path = CHEMIN_DOMAINES) -> dict[str, Domaine]:
    """Lit et valide tous les domaines du fichier."""
    contenu = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    return {nom.lower(): Domaine.model_validate(champs) for nom, champs in contenu.items()}


def exiger_domaine(domaines: dict[str, Domaine], nom: str) -> Domaine:
    """Renvoie la configuration du domaine, ou lève ``DomaineRefuse``."""
    domaine = domaines.get(nom.lower())
    if domaine is None:
        raise DomaineRefuse(f"{nom} : domaine absent de la configuration")
    if domaine.licence.lower() == "unknown":
        raise DomaineRefuse(f"{nom} : licence inconnue")
    if not domaine.actif:
        raise DomaineRefuse(f"{nom} : domaine inactif")
    return domaine
