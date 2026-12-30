"""Téléchargement d'un lot de vues, avec journal et reprise.

Pour chaque registre, ``<racine>/<empreinte du manifeste>/`` contient :

- ``manifeste.json`` : le manifeste tel que reçu ;
- ``journal.jsonl`` : une ligne par vue téléchargée (lien permanent, somme de contrôle, date) ;
- ``vues/0001.jpg``… : les images, que l'on peut supprimer après transcription.

Le journal fait foi : une vue déjà journalisée n'est pas redemandée au site, même si son image
a été supprimée depuis.
"""

import hashlib
import json
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final

from pydantic import AfterValidator, Field

from doudoumil_search.collecte.accords import Accord, AccordAbsent
from doudoumil_search.collecte.client import Client
from doudoumil_search.collecte.manifeste import Registre, Vue, hote, lire_manifeste
from doudoumil_search.pivot import Source, _exiger_fuseau, _ModelePivot, fabriquer_id
from doudoumil_search.registre import UrlHttps

journal = logging.getLogger(__name__)

PLAFOND_OCTETS: Final = 10 * 1000**3  # 10 Go d'images présentes en même temps
JOURNAL: Final = "journal.jsonl"
MANIFESTE: Final = "manifeste.json"


class ImageInvalide(RuntimeError):
    """Le fichier reçu n'est pas une image JPEG complète."""


class VueCollectee(_ModelePivot):
    """Ligne du journal : une vue téléchargée et sa provenance."""

    numero: int = Field(ge=1)
    url_vue: UrlHttps
    url_image: UrlHttps
    fichier: str
    octets: int = Field(ge=1)
    sha256: str
    largeur: int = Field(ge=1, description="Largeur réelle de l'image reçue")
    hauteur: int = Field(ge=1, description="Hauteur réelle de l'image reçue")
    collectee_le: Annotated[datetime, AfterValidator(_exiger_fuseau)]


@dataclass(frozen=True)
class Bilan:
    """Résultat d'un lot."""

    telechargees: int
    deja_faites: int
    restreintes: int
    arret: str | None = None


def dossier_registre(racine: Path, url_manifeste: str) -> Path:
    return racine / fabriquer_id(Source.ARCHIVES, url_manifeste)


def charger_registre(client: Client, url_manifeste: str, racine: Path) -> Registre:
    """Lit le manifeste, sur le disque s'il y est déjà, sinon sur le site."""
    fichier = dossier_registre(racine, url_manifeste) / MANIFESTE
    if fichier.exists():
        return lire_manifeste(json.loads(fichier.read_bytes()), url_manifeste)
    contenu = client.lire(url_manifeste, "application/json")
    registre = lire_manifeste(json.loads(contenu), url_manifeste)
    _ecrire(fichier, contenu)
    return registre


def lire_journal(dossier: Path) -> list[VueCollectee]:
    """Vues déjà téléchargées ; une dernière ligne coupée par une interruption est ignorée."""
    fichier = dossier / JOURNAL
    if not fichier.exists():
        return []
    lignes = fichier.read_text(encoding="utf-8").split("\n")
    # Le dernier élément suit le dernier saut de ligne : vide, ou ligne incomplète.
    return [VueCollectee.model_validate_json(ligne) for ligne in lignes[:-1]]


def collecter(
    client: Client,
    registre: Registre,
    accord: Accord,
    racine: Path,
    numeros: Iterable[int] | None = None,
    *,
    plafond_octets: int = PLAFOND_OCTETS,
    maintenant: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Bilan:
    """Télécharge les vues demandées (toutes par défaut) qui ne l'ont pas encore été.

    S'arrête avant de dépasser le nombre de vues accordé pour le site ou le plafond d'espace
    disque. Un refus du site remonte à l'appelant ; les vues déjà reçues restent journalisées.
    """
    site = hote(registre.url_manifeste)
    if client.site != site:
        raise AccordAbsent(f"le client est ouvert sur {client.site} et non sur {site}")
    dossier = dossier_registre(racine, registre.url_manifeste)
    _reparer_journal(dossier / JOURNAL)
    faites = {v.numero for v in lire_journal(dossier)}
    total_site = _compter_vues(racine, site)
    espace = sum(f.stat().st_size for f in racine.glob("*/vues/*.jpg"))

    telechargees = deja_faites = restreintes = 0
    arret = None
    for vue in _choisir(registre, numeros):
        if vue.numero in faites:
            deja_faites += 1
            continue
        if vue.acces_restreint:
            restreintes += 1
            continue
        if total_site >= accord.vues_max:
            arret = f"nombre de vues accordé atteint pour {site} ({accord.vues_max})"
            break
        # La taille n'est connue qu'après réception : on s'arrête dès que le plafond est atteint.
        if espace >= plafond_octets:
            arret = f"plafond d'espace disque atteint ({plafond_octets / 1000**3:g} Go)"
            break
        collectee = _collecter_vue(client, vue, dossier, maintenant())
        telechargees += 1
        total_site += 1
        espace += collectee.octets
        journal.info("vue %d/%d", vue.numero, len(registre.vues))
    return Bilan(telechargees, deja_faites, restreintes, arret)


def _choisir(registre: Registre, numeros: Iterable[int] | None) -> Iterator[Vue]:
    if numeros is None:
        yield from registre.vues
        return
    voulus = sorted(set(numeros))
    if voulus and not 1 <= voulus[0] <= voulus[-1] <= len(registre.vues):
        raise ValueError(f"le registre compte {len(registre.vues)} vues")
    for numero in voulus:
        yield registre.vues[numero - 1]


def _collecter_vue(client: Client, vue: Vue, dossier: Path, date: datetime) -> VueCollectee:
    contenu = client.lire(vue.url_image, "image/jpeg")
    largeur, hauteur = dimensions_jpeg(contenu)
    if (largeur, hauteur) != (vue.largeur, vue.hauteur):
        journal.warning(
            "vue %d reçue en %dx%d au lieu de %dx%d : zones à convertir",
            *(vue.numero, largeur, hauteur, vue.largeur, vue.hauteur),
        )
    fichier = f"vues/{vue.numero:04d}.jpg"
    _ecrire(dossier / fichier, contenu)
    collectee = VueCollectee(
        numero=vue.numero,
        url_vue=vue.url_vue,
        url_image=vue.url_image,
        fichier=fichier,
        octets=len(contenu),
        sha256=hashlib.sha256(contenu).hexdigest(),
        largeur=largeur,
        hauteur=hauteur,
        collectee_le=date,
    )
    with (dossier / JOURNAL).open("a", encoding="utf-8") as sortie:
        sortie.write(collectee.model_dump_json() + "\n")
    return collectee


def _compter_vues(racine: Path, site: str) -> int:
    """Vues déjà téléchargées depuis ce site, tous registres confondus."""
    return sum(
        hote(vue.url_vue) == site
        for fichier in racine.glob(f"*/{JOURNAL}")
        for vue in lire_journal(fichier.parent)
    )


def _reparer_journal(fichier: Path) -> None:
    """Retire une dernière ligne incomplète, pour que la suivante ne s'y accole pas."""
    if fichier.exists():
        contenu = fichier.read_bytes()
        complet = contenu[: contenu.rfind(b"\n") + 1]
        if complet != contenu:
            _ecrire(fichier, complet)


def _ecrire(fichier: Path, contenu: bytes) -> None:
    """Écrit d'un bloc : un fichier présent est toujours complet."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    partiel = fichier.with_name(fichier.name + ".part")
    partiel.write_bytes(contenu)
    partiel.replace(fichier)


def dimensions_jpeg(contenu: bytes) -> tuple[int, int]:
    """Largeur et hauteur lues dans l'en-tête d'un JPEG complet.

    Raises:
        ImageInvalide: le contenu n'est pas un JPEG ou il est tronqué.
    """
    if not contenu.startswith(b"\xff\xd8") or not contenu.rstrip(b"\0").endswith(b"\xff\xd9"):
        raise ImageInvalide("JPEG absent ou tronqué")
    position = 2
    while position + 9 <= len(contenu) and contenu[position] == 0xFF:
        marqueur = contenu[position + 1]
        if marqueur == 0xFF:  # octet de remplissage
            position += 1
            continue
        # SOF0 à SOF15, sauf DHT (C4), JPG (C8) et DAC (CC), qui ne portent pas de dimensions.
        if 0xC0 <= marqueur <= 0xCF and marqueur not in (0xC4, 0xC8, 0xCC):
            hauteur = int.from_bytes(contenu[position + 5 : position + 7])
            largeur = int.from_bytes(contenu[position + 7 : position + 9])
            return largeur, hauteur
        position += 2 + int.from_bytes(contenu[position + 2 : position + 4])
    raise ImageInvalide("dimensions du JPEG introuvables")
