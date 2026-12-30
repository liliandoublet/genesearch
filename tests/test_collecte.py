"""Tests de la collecte : un faux site remplace le réseau, aucune requête réelle n'est émise."""

import copy
import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.request import Request

import pytest

from doudoumil_search.collecte.__main__ import lire_intervalle, main
from doudoumil_search.collecte.accords import Accord, AccordAbsent, lire_accord
from doudoumil_search.collecte.client import AccesRefuse, Client, Reponse
from doudoumil_search.collecte.lot import (
    JOURNAL,
    ImageInvalide,
    charger_registre,
    collecter,
    dimensions_jpeg,
    dossier_registre,
    lire_journal,
)
from doudoumil_search.collecte.manifeste import ManifesteInvalide, lire_manifeste

SITE = "archives67.alsace.eu"
ARK = f"https://{SITE}/ark:/78665/2023531"
URL_MANIFESTE = f"{ARK}/manifest"
ROBOTS = b"User-agent: *\nCrawl-delay: 5\nDisallow: /data/\nDisallow: /img/\n"
INSTANT = datetime(2027, 1, 20, 12, 0, tzinfo=UTC)
ACCORD = Accord(
    recu_le=date(2027, 1, 15),
    reference="Courriel du 15/01/2027",
    contact="contact@exemple.fr",
    vues_max=100,
    intervalle_s=5,
)


def jpeg(largeur: int = 3808, hauteur: int = 3296) -> bytes:
    """JPEG réduit à ses en-têtes : JFIF, puis SOF0 avec les dimensions."""
    jfif = b"\xff\xe0\x00\x10JFIF\x00" + bytes(9)
    sof = b"\xff\xc0\x00\x0b\x08" + hauteur.to_bytes(2) + largeur.to_bytes(2) + b"\x01\x01\x11\x00"
    return b"\xff\xd8" + jfif + sof + b"\xff\xd9"


def fabriquer_manifeste(vues: int = 3) -> dict[str, Any]:
    """Manifeste réduit, de même structure que celui lu sur archives67.alsace.eu."""
    return {
        "attribution": "Archives d'Alsace Site de Strasbourg",
        "related": ARK,
        "label": "1810  - (1810) ",
        "license": "Licence ouverte 2.0 Etalab",
        "metadata": [{"label": "Lieu", "value": "NIEDERBETSCHDORF"}],
        "sequences": [
            {
                "canvases": [
                    {
                        "width": 3808,
                        "height": 3296,
                        "ligeoPermalink": f"{ARK}/img:FRAD067_{n}",
                        "ligeoRestrictedAccess": False,
                        "images": [
                            {
                                "resource": {
                                    "service": {"@id": f"https://{SITE}/iiif/FRAD067_{n}.jpg"}
                                }
                            }
                        ],
                    }
                    for n in range(1, vues + 1)
                ]
            }
        ],
    }


class FauxSite:
    """Répond aux requêtes et note leur adresse, leur agent et leur heure."""

    def __init__(self) -> None:
        self.heure = 0.0
        self.appels: list[tuple[float, str]] = []
        self.agents: set[str | None] = set()
        self.pages: dict[str, Reponse] = {
            f"https://{SITE}/robots.txt": Reponse(200, "text/plain", ROBOTS),
            URL_MANIFESTE: Reponse(
                200, "application/json", json.dumps(fabriquer_manifeste()).encode()
            ),
        }

    def ouvrir(self, requete: Request) -> Reponse:
        self.appels.append((self.heure, requete.full_url))
        self.agents.add(requete.get_header("User-agent"))
        return self.pages.get(requete.full_url, Reponse(200, "image/jpeg", jpeg()))

    def attendre(self, duree: float) -> None:
        self.heure += duree

    def client(self, intervalle_s: float = 5) -> Client:
        return Client(
            SITE,
            contact="contact@exemple.fr",
            intervalle_s=intervalle_s,
            ouvrir=self.ouvrir,
            horloge=lambda: self.heure,
            attendre=self.attendre,
        )

    @property
    def images(self) -> list[str]:
        return [url for _, url in self.appels if "/iiif/" in url]


def url_image(numero: int) -> str:
    return f"https://{SITE}/iiif/FRAD067_{numero}.jpg/full/max/0/default.jpg"


@pytest.fixture
def site() -> FauxSite:
    return FauxSite()


# Manifeste


def test_manifeste_donne_un_lien_permanent_par_vue() -> None:
    registre = lire_manifeste(fabriquer_manifeste(), URL_MANIFESTE)
    assert [v.numero for v in registre.vues] == [1, 2, 3]
    assert registre.vues[1].url_vue == f"{ARK}/img:FRAD067_2"
    assert registre.vues[1].url_image == url_image(2)
    assert registre.titre == "1810  - (1810)"


def _sans_lien(manifeste: dict[str, Any]) -> None:
    del manifeste["sequences"][0]["canvases"][1]["ligeoPermalink"]


def _vue_ailleurs(manifeste: dict[str, Any]) -> None:
    manifeste["sequences"][0]["canvases"][0]["ligeoPermalink"] = "https://ailleurs.fr/vue"


def _image_ailleurs(manifeste: dict[str, Any]) -> None:
    service = manifeste["sequences"][0]["canvases"][0]["images"][0]["resource"]["service"]
    service["@id"] = "https://ailleurs.fr/iiif/1"


def _sans_vue(manifeste: dict[str, Any]) -> None:
    manifeste["sequences"][0]["canvases"] = []


@pytest.mark.parametrize("abimer", [_sans_lien, _vue_ailleurs, _image_ailleurs, _sans_vue])
def test_manifeste_sans_source_verifiable_refuse(abimer: Callable[[dict[str, Any]], None]) -> None:
    manifeste = copy.deepcopy(fabriquer_manifeste())
    abimer(manifeste)
    with pytest.raises(ManifesteInvalide):
        lire_manifeste(manifeste, URL_MANIFESTE)


# Client


def test_rythme_et_identification(site: FauxSite) -> None:
    client = site.client()
    for numero in (1, 2):
        client.lire(url_image(numero), "image/jpeg")
    assert [heure for heure, _ in site.appels] == [0, 5, 10]
    assert site.agents == {"doudoumil-search/0.1 (contact: contact@exemple.fr)"}


@pytest.mark.parametrize(("demande", "robots", "attendu"), [(1, 5, 5), (5, 12, 12), (20, 5, 20)])
def test_le_delai_le_plus_long_s_impose(
    site: FauxSite, demande: float, robots: int, attendu: float
) -> None:
    regles = f"User-agent: *\nCrawl-delay: {robots}\n".encode()
    site.pages[f"https://{SITE}/robots.txt"] = Reponse(200, "text/plain", regles)
    site.client(demande).lire(url_image(1), "image/jpeg")
    assert site.appels[1][0] == attendu


@pytest.mark.parametrize(
    "url", [f"https://{SITE}/data/files/1.jpg", "https://ailleurs.fr/1.jpg", f"http://{SITE}/1"]
)
def test_adresse_interdite_jamais_demandee(site: FauxSite, url: str) -> None:
    with pytest.raises(AccesRefuse):
        site.client().lire(url, "image/jpeg")
    assert url not in [appel for _, appel in site.appels]


@pytest.mark.parametrize(
    "reponse",
    [Reponse(code, "image/jpeg", b"") for code in (302, 401, 403, 429, 503)]
    + [Reponse(200, "text/html", b"<html>Anubis</html>")],
)
def test_refus_du_site_arrete_sans_insister(site: FauxSite, reponse: Reponse) -> None:
    site.pages[url_image(1)] = reponse
    with pytest.raises(AccesRefuse):
        site.client().lire(url_image(1), "image/jpeg")
    assert site.images == [url_image(1)]


@pytest.mark.parametrize("code", [403, 500])
def test_robots_illisible_bloque_tout(site: FauxSite, code: int) -> None:
    site.pages[f"https://{SITE}/robots.txt"] = Reponse(code, "text/plain", b"")
    with pytest.raises(AccesRefuse):
        site.client().lire(url_image(1), "image/jpeg")
    assert site.images == []


# Accords

ACCORD_TOML = """
["archives67.alsace.eu"]
recu_le = 2027-01-15
reference = "Courriel du 15/01/2027"
contact = "contact@exemple.fr"
vues_max = 100
intervalle_s = 5
expire_le = 2027-12-31
"""


def test_accord_en_vigueur(tmp_path: Path) -> None:
    fichier = tmp_path / "accords.toml"
    fichier.write_text(ACCORD_TOML, encoding="utf-8")
    assert lire_accord(fichier, SITE, date(2027, 12, 31)).vues_max == 100


@pytest.mark.parametrize(
    ("site_demande", "jour"),
    [
        ("archives68.alsace.eu", date(2027, 2, 1)),
        (SITE, date(2027, 1, 14)),
        (SITE, date(2028, 1, 1)),
    ],
)
def test_accord_absent_ou_hors_periode(tmp_path: Path, site_demande: str, jour: date) -> None:
    fichier = tmp_path / "accords.toml"
    fichier.write_text(ACCORD_TOML, encoding="utf-8")
    with pytest.raises(AccordAbsent):
        lire_accord(fichier, site_demande, jour)


def test_commande_vues_refusee_sans_accord(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Le refus précède toute requête : le test échouerait autrement sur le réseau."""
    assert main(["--donnees", str(tmp_path), "vues", URL_MANIFESTE]) == 1
    assert "aucun accord enregistré" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


# Lot


def lancer(site: FauxSite, racine: Path, accord: Accord = ACCORD, **options: Any) -> Any:
    client = site.client()
    registre = charger_registre(client, URL_MANIFESTE, racine)
    return collecter(client, registre, accord, racine, maintenant=lambda: INSTANT, **options)


def test_lot_complet_et_journal(site: FauxSite, tmp_path: Path) -> None:
    bilan = lancer(site, tmp_path)
    assert (bilan.telechargees, bilan.deja_faites, bilan.arret) == (3, 0, None)
    dossier = dossier_registre(tmp_path, URL_MANIFESTE)
    vues = lire_journal(dossier)
    assert [v.url_vue for v in vues] == [f"{ARK}/img:FRAD067_{n}" for n in (1, 2, 3)]
    assert (vues[0].largeur, vues[0].hauteur) == (3808, 3296)
    assert (dossier / vues[0].fichier).read_bytes() == jpeg()


def test_reprise_sans_redemander_meme_si_images_supprimees(site: FauxSite, tmp_path: Path) -> None:
    lancer(site, tmp_path, numeros=[1, 2])
    for image in tmp_path.glob("*/vues/*.jpg"):
        image.unlink()
    bilan = lancer(site, tmp_path)
    assert (bilan.telechargees, bilan.deja_faites) == (1, 2)
    assert site.images == [url_image(n) for n in (1, 2, 3)]
    assert [url for _, url in site.appels].count(URL_MANIFESTE) == 1


def test_journal_coupe_par_une_interruption(site: FauxSite, tmp_path: Path) -> None:
    lancer(site, tmp_path, numeros=[1])
    fichier = dossier_registre(tmp_path, URL_MANIFESTE) / JOURNAL
    with fichier.open("a", encoding="utf-8") as sortie:
        sortie.write('{"numero": 2, "url')
    lancer(site, tmp_path)
    assert [v.numero for v in lire_journal(fichier.parent)] == [1, 2, 3]


def test_nombre_de_vues_accorde_compte_tous_les_lots(site: FauxSite, tmp_path: Path) -> None:
    accord = ACCORD.model_copy(update={"vues_max": 2})
    lancer(site, tmp_path, accord, numeros=[3])
    bilan = lancer(site, tmp_path, accord)
    assert bilan.telechargees == 1
    assert "accordé" in bilan.arret
    assert len(site.images) == 2


def test_plafond_d_espace_disque(site: FauxSite, tmp_path: Path) -> None:
    bilan = lancer(site, tmp_path, plafond_octets=len(jpeg()) + 1)
    assert bilan.telechargees == 2
    assert "plafond" in bilan.arret


def test_vue_en_acces_restreint_non_demandee(site: FauxSite, tmp_path: Path) -> None:
    manifeste = fabriquer_manifeste()
    manifeste["sequences"][0]["canvases"][1]["ligeoRestrictedAccess"] = True
    site.pages[URL_MANIFESTE] = Reponse(200, "application/json", json.dumps(manifeste).encode())
    bilan = lancer(site, tmp_path)
    assert (bilan.telechargees, bilan.restreintes) == (2, 1)
    assert url_image(2) not in site.images


def test_refus_en_cours_de_lot_garde_les_vues_recues(site: FauxSite, tmp_path: Path) -> None:
    site.pages[url_image(2)] = Reponse(429, "text/plain", b"")
    with pytest.raises(AccesRefuse):
        lancer(site, tmp_path)
    vues = lire_journal(dossier_registre(tmp_path, URL_MANIFESTE))
    assert [v.numero for v in vues] == [1]
    assert url_image(3) not in site.images


def test_image_tronquee_non_enregistree(site: FauxSite, tmp_path: Path) -> None:
    site.pages[url_image(1)] = Reponse(200, "image/jpeg", jpeg()[:-2])
    with pytest.raises(ImageInvalide):
        lancer(site, tmp_path)
    assert list(tmp_path.glob("*/vues/*")) == []


def test_numero_hors_du_registre(site: FauxSite, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="3 vues"):
        lancer(site, tmp_path, numeros=[4])


def test_dimensions_jpeg() -> None:
    assert dimensions_jpeg(jpeg(1904, 1648)) == (1904, 1648)


def test_lire_intervalle() -> None:
    assert list(lire_intervalle("5")) == [5]
    assert list(lire_intervalle("2-4")) == [2, 3, 4]
