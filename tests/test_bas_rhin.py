"""Tests de l'adaptateur du Bas-Rhin sur des manifestes réels allégés."""

import asyncio
import json
from pathlib import Path

import pytest

from adapters.bas_rhin import BasRhin, ManifesteInvalide
from core.client import Client
from core.modeles import Item, Query, TypeDocument
from core.robots import analyser
from outils import FIXTURES, HOTE, ROBOTS, FausseSession, Horloge, ReponseBrute, domaine


def manifeste(ark: str) -> str:
    return (FIXTURES / f"manifeste_{ark}.json").read_text(encoding="utf-8")


def enumerer(dossier: Path, q: Query, sans_images: str = "") -> tuple[list[Item], FausseSession]:
    def repondre(url: str) -> ReponseBrute | None:
        if url.endswith("robots.txt"):
            return None
        ark = url.split("/")[-2]
        if ark == sans_images:
            return ReponseBrute(content=b"<!DOCTYPE html><html><title></title></html>")
        return ReponseBrute(content=manifeste(ark).encode())

    horloge = Horloge()
    session = FausseSession(repondre, horloge)
    client = Client(
        {HOTE: domaine()}, dossier, session=session, dormir=horloge.dormir, horloge=horloge
    )

    async def parcourir() -> list[Item]:
        return [item async for item in BasRhin(client).enumerate(q)]

    return asyncio.run(parcourir()), session


@pytest.mark.parametrize(
    ("ark", "type_", "cote", "annees"),
    [
        ("2023531", TypeDocument.DECES, None, (1810, 1810)),
        ("2099051", TypeDocument.NAISSANCE, None, (1831, 1831)),
        # Des mariages, mais dans un registre paroissial.
        ("2104746", TypeDocument.PAROISSIAL, "3 E 487 /9", (1732, 1778)),
        ("2004611", TypeDocument.TABLE_DECENNALE, "4 E 900 /16", (1893, 1902)),
        # Cote portée par le niveau parent, dans « Contexte ».
        ("2072646", TypeDocument.DECES, "4 E 428 /6", (1855, 1855)),
    ],
)
def test_metadonnees(
    tmp_path: Path, ark: str, type_: TypeDocument, cote: str | None, annees: tuple[int, int]
) -> None:
    items, _ = enumerer(tmp_path, Query(arks=(f"ark:/78665/{ark}",)))
    assert [item.page for item in items] == list(range(1, len(items) + 1))
    assert {(i.type, i.cote, i.annee_debut, i.annee_fin) for i in items} == {(type_, cote, *annees)}
    assert {item.ark for item in items} == {f"ark:/78665/{ark}"}


def test_url_image_prouvee_en_reconnaissance(tmp_path: Path) -> None:
    items, _ = enumerer(tmp_path, Query(arks=("ark:/78665/2023531",), page_max=1))
    (item,) = items
    lot = "FRAD067_0098NUM97001010"
    # URL exacte qui a servi l'image de RECON.md, §2.1.
    assert BasRhin(None).image_url(item) == (
        f"https://{HOTE}/iiif/FRAD067_0098NUM/FRAD067_0098NUM970/{lot}/{lot}_1.jpg"
        "/full/max/0/default.jpg"
    )
    assert item.source == f"https://{HOTE}/ark:/78665/2023531/img:{lot}_1"
    regles = analyser(ROBOTS.decode())
    assert regles.autorise(BasRhin(None).image_url(item))


def test_plage_de_pages_et_un_seul_manifeste(tmp_path: Path) -> None:
    items, session = enumerer(tmp_path, Query(arks=("ark:/78665/2023531",), page_min=3, page_max=5))
    assert [item.page for item in items] == [3, 4, 5]
    assert len(session.appels) == 2  # robots.txt et le manifeste


def test_notice_sans_images_ignoree(tmp_path: Path) -> None:
    items, _ = enumerer(
        tmp_path,
        Query(arks=("ark:/78665/2072720", "ark:/78665/2023531")),
        sans_images="2072720",
    )
    assert len(items) == 9


def _modifie(chemin: str, valeur: str) -> tuple[str, str]:
    donnees = json.loads(manifeste("2023531"))
    canvas = donnees["sequences"][0]["canvases"][0]
    if chemin == "licence":
        donnees["license"] = valeur
    elif chemin == "service":
        canvas["images"][0]["resource"]["service"]["@id"] = valeur
    else:
        next(m for m in donnees["metadata"] if m["label"] == "Contexte")["value"] = valeur
    return json.dumps(donnees), canvas["@id"]


@pytest.mark.parametrize(
    ("chemin", "valeur"),
    [
        ("licence", "Tous droits réservés"),
        ("service", f"https://{HOTE}/data/files/a.jpg"),
        ("service", "https://ailleurs.fr/iiif/a.jpg"),
        ("contexte", "Commune de X > Etat civil > Publications"),
        ("contexte", "Commune de X > Etat civil > Naissances, mariages"),
    ],
)
def test_manifeste_inattendu_refuse(chemin: str, valeur: str) -> None:
    texte, url = _modifie(chemin, valeur)
    with pytest.raises(ManifesteInvalide):
        BasRhin(None).parse_meta(texte, url)
