"""Accords écrits des services d'archives : sans accord, aucune image n'est téléchargée.

Les accords sont décrits dans ``data/accords.toml``, qui n'est pas versionné, avec une table
par site :

    ["archives67.alsace.eu"]
    recu_le = 2027-01-15
    reference = "Courriel des Archives d'Alsace du 15/01/2027"
    contact = "adresse@exemple.fr"
    vues_max = 10000
    intervalle_s = 5
    expire_le = 2027-12-31   # facultatif
"""

import tomllib
from datetime import date
from pathlib import Path
from typing import Annotated

from pydantic import Field, StringConstraints

from doudoumil_search.pivot import _ModelePivot
from doudoumil_search.registre import TexteNonVide


class AccordAbsent(PermissionError):
    """Aucun accord valable ne couvre le téléchargement demandé."""


class Accord(_ModelePivot):
    """Conditions acceptées par un service d'archives pour un site."""

    recu_le: date
    reference: TexteNonVide
    # Envoyé dans l'en-tête User-Agent : ASCII imprimable, sans parenthèse.
    contact: Annotated[str, StringConstraints(pattern=r"^[!-'*-~]+$")] = Field(
        description="Adresse communiquée au site avec chaque requête"
    )
    vues_max: int = Field(ge=1, description="Nombre total de vues autorisé sur ce site")
    intervalle_s: float = Field(ge=1, description="Délai minimal entre deux requêtes")
    expire_le: date | None = None


def lire_accord(fichier: Path, site: str, aujourd_hui: date) -> Accord:
    """Accord en vigueur pour ``site``.

    Raises:
        AccordAbsent: pas de fichier, pas d'accord pour ce site, ou accord hors période.
    """
    if not fichier.exists():
        raise AccordAbsent(f"aucun accord enregistré : {fichier} n'existe pas")
    brut = tomllib.loads(fichier.read_text(encoding="utf-8")).get(site)
    if brut is None:
        raise AccordAbsent(f"aucun accord enregistré pour {site} dans {fichier}")
    accord = Accord(**brut)
    if accord.recu_le > aujourd_hui:
        raise AccordAbsent(f"l'accord pour {site} est daté du {accord.recu_le}, dans le futur")
    if accord.expire_le is not None and accord.expire_le < aujourd_hui:
        raise AccordAbsent(f"l'accord pour {site} a expiré le {accord.expire_le}")
    return accord
