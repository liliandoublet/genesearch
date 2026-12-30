"""Tests du client : débit, robots.txt, refus des domaines et arrêt sur blocage."""

import asyncio
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from curl_cffi import CurlError

from core.antibot import Blocked, RateLimited, is_blocked
from core.client import ESSAIS, Client, ErreurHttp, SeauJetons
from core.config import DomaineRefuse, charger_domaines
from core.robots import InterditParRobots, analyser
from outils import (
    ANUBIS,
    DEFI_ISERE,
    HOTE,
    ROBOTS,
    FausseSession,
    Horloge,
    ReponseBrute,
    domaine,
)

URL = f"https://{HOTE}/iiif/a.jpg/full/max/0/default.jpg"


def monter(
    dossier: Path, repondre: Callable[[str], Any], **domaines: Any
) -> tuple[Client, FausseSession]:
    horloge = Horloge()
    session = FausseSession(repondre, horloge)
    client = Client(
        domaines or {HOTE: domaine()},
        dossier,
        session=session,
        dormir=horloge.dormir,
        horloge=horloge,
    )
    return client, session


def images(url: str) -> ReponseBrute | None:
    return None if url.endswith("robots.txt") else ReponseBrute(content=b"\xff\xd8image")


def lire_journal(dossier: Path) -> list[str]:
    return (dossier / "blocks.log").read_text(encoding="utf-8").splitlines()


def test_delai_respecte_entre_chaque_requete(tmp_path: Path) -> None:
    client, session = monter(tmp_path, images)

    async def lot() -> None:
        # Lancées ensemble : le client doit les espacer lui-même.
        await asyncio.gather(*(client.get(f"{URL}?n={n}") for n in range(30)))

    asyncio.run(lot())
    heures = [heure for heure, _, _ in session.appels]
    ecarts = [suivante - heure for heure, suivante in pairwise(heures)]
    assert len(ecarts) == 30  # robots.txt, puis 30 images
    assert min(ecarts) >= 5.0
    assert max(ecarts) <= 6.5
    assert len({round(ecart, 3) for ecart in ecarts}) > 10  # délai aléatoire


def test_crawl_delay_prime_sur_la_configuration(tmp_path: Path) -> None:
    client, session = monter(
        tmp_path,
        lambda url: (
            ReponseBrute(content=b"User-agent: *\nCrawl-delay: 20\n")
            if url.endswith("robots.txt")
            else images(url)
        ),
        **{HOTE: domaine(gigue=0.0)},
    )

    async def lot() -> None:
        await client.get(URL)
        await client.get(URL)

    asyncio.run(lot())
    assert session.appels[2][0] - session.appels[1][0] == pytest.approx(20.0)


def test_delai_conserve_apres_relance_du_processus(tmp_path: Path) -> None:
    horloge = Horloge()
    assert SeauJetons(tmp_path / "debit.db", horloge).reserver(HOTE, 5.0) == 0.0
    horloge.heure += 1.0
    assert SeauJetons(tmp_path / "debit.db", horloge).reserver(HOTE, 5.0) == pytest.approx(4.0)


def test_robot_annonce_sous_son_nom(tmp_path: Path) -> None:
    client, session = monter(tmp_path, images)
    asyncio.run(client.get(URL))
    assert all(
        entetes["User-Agent"].startswith("genesearch/") and "Mozilla" not in entetes["User-Agent"]
        for _, _, entetes in session.appels
    )


@pytest.mark.parametrize(
    ("url", "domaines"),
    [
        ("https://inconnu.fr/a.jpg", {HOTE: domaine()}),
        (URL, {HOTE: domaine(actif=False)}),
        (URL, {HOTE: domaine(licence="unknown")}),
    ],
)
def test_domaine_refuse_sans_aucune_requete(
    tmp_path: Path, url: str, domaines: dict[str, Any]
) -> None:
    client, session = monter(tmp_path, images, **domaines)
    with pytest.raises(DomaineRefuse):
        asyncio.run(client.get(url))
    assert session.appels == []


def test_url_interdite_par_robots(tmp_path: Path) -> None:
    client, session = monter(tmp_path, images)
    with pytest.raises(InterditParRobots):
        asyncio.run(client.get(f"https://{HOTE}/data/files/a.jpg"))
    assert session.urls == [f"https://{HOTE}/robots.txt"]


@pytest.mark.parametrize("corps", [ANUBIS, DEFI_ISERE])
def test_defi_servi_en_200_arrete_le_domaine(tmp_path: Path, corps: bytes) -> None:
    client, session = monter(
        tmp_path, lambda url: None if url.endswith("robots.txt") else ReponseBrute(content=corps)
    )

    async def lot() -> None:
        for _ in range(3):
            with pytest.raises(Blocked):
                await client.get(URL)

    asyncio.run(lot())
    assert session.urls.count(URL) == 1  # aucun nouvel essai
    assert len(lire_journal(tmp_path)) == 1


def test_403_journalise_une_ligne_par_requete(tmp_path: Path) -> None:
    client, _ = monter(
        tmp_path, lambda url: None if url.endswith("robots.txt") else ReponseBrute(403)
    )
    with pytest.raises(Blocked):
        asyncio.run(client.get(URL))
    (ligne,) = lire_journal(tmp_path)
    assert ligne.split("\t")[1:] == [HOTE, "403", "HTTP 403", URL]


def test_robots_illisible_bloque_tout(tmp_path: Path) -> None:
    client, session = monter(tmp_path, lambda url: ReponseBrute(content=DEFI_ISERE))
    with pytest.raises(Blocked):
        asyncio.run(client.get(URL))
    assert URL not in session.urls


def test_429_attend_le_delai_demande(tmp_path: Path) -> None:
    reponses = [ReponseBrute(429, headers={"Retry-After": "120"}), ReponseBrute(content=b"ok")]
    client, session = monter(
        tmp_path, lambda url: None if url.endswith("robots.txt") else reponses.pop(0)
    )
    assert asyncio.run(client.get(URL)).content == b"ok"
    assert session.appels[2][0] - session.appels[1][0] >= 120
    assert len(lire_journal(tmp_path)) == 1


def test_429_trop_long_abandonne(tmp_path: Path) -> None:
    client, session = monter(
        tmp_path,
        lambda url: (
            None
            if url.endswith("robots.txt")
            else ReponseBrute(429, headers={"Retry-After": "86400"})
        ),
    )
    with pytest.raises(RateLimited):
        asyncio.run(client.get(URL))
    assert session.urls.count(URL) == 1


@pytest.mark.parametrize("panne", [CurlError("coupure"), ReponseBrute(500)])
def test_panne_reessayee_avec_recul_puis_abandonnee(tmp_path: Path, panne: Any) -> None:
    client, session = monter(tmp_path, lambda url: None if url.endswith("robots.txt") else panne)
    with pytest.raises(ErreurHttp):
        asyncio.run(client.get(URL))
    heures = [heure for heure, url, _ in session.appels if url == URL]
    assert len(heures) == ESSAIS
    ecarts = [suivante - heure for heure, suivante in pairwise(heures)]
    assert ecarts == sorted(ecarts)
    assert ecarts[0] >= 10


def test_404_non_reessaye(tmp_path: Path) -> None:
    client, session = monter(
        tmp_path, lambda url: None if url.endswith("robots.txt") else ReponseBrute(404)
    )
    with pytest.raises(ErreurHttp):
        asyncio.run(client.get(URL))
    assert session.urls.count(URL) == 1


def test_redirection_vers_un_domaine_non_autorise(tmp_path: Path) -> None:
    client, session = monter(
        tmp_path,
        lambda url: (
            None
            if url.endswith("robots.txt")
            else ReponseBrute(302, headers={"Location": "https://ailleurs.fr/a.jpg"})
        ),
    )
    with pytest.raises(DomaineRefuse):
        asyncio.run(client.get(URL))
    assert "https://ailleurs.fr/a.jpg" not in session.urls


def test_page_html_ordinaire_non_bloquee() -> None:
    assert is_blocked(200, {}, b"<!DOCTYPE html><title>4 E 428 /26</title>") is None


def test_robots_du_bas_rhin() -> None:
    regles = analyser(ROBOTS.decode())
    assert regles.crawl_delay == 5.0
    assert regles.autorise(URL)
    assert regles.autorise(f"https://{HOTE}/ark:/78665/2023531/manifest")
    assert not regles.autorise(f"https://{HOTE}/img/a.jpg")
    assert not regles.autorise(f"https://{HOTE}/archive/fonds/FRAD067/view:156890")
    assert not regles.autorise(f"https://{HOTE}/archive/recherche/simple?q=a")
    assert regles.autorise(f"https://{HOTE}/archive/recherche/simple")


def test_robots_groupe_nomme_et_regle_la_plus_longue() -> None:
    texte = (
        "User-agent: autre\nUser-agent: GeneSearch\nDisallow: /a\nAllow: /a/b$\n\n"
        "User-agent: *\nDisallow: /\n"
    )
    regles = analyser(texte)
    assert regles.autorise("https://x.fr/z")
    assert not regles.autorise("https://x.fr/a/c")
    assert regles.autorise("https://x.fr/a/b")
    assert not regles.autorise("https://x.fr/a/bc")


def test_configuration_livree() -> None:
    domaines = charger_domaines()
    assert domaines[HOTE].actif
    assert domaines[HOTE].delai >= 5.0
    assert not domaines["archivesenligne1.archives-isere.fr"].actif
