"""Tests des commandes de bout en bout, avec un site et un moteur d'OCR simulés."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

import cli
from adapters.bas_rhin import BasRhin
from core.client import Client
from core.config import Domaine
from core.md import lire
from core.modeles import Query
from core.ocr import ErreurOcr, Moteur, MoteurAbsent, Transcription
from core.queue import EtageOccupe, Etat, File, etage_exclusif
from core.store import Stockage
from outils import ANUBIS, FIXTURES, HOTE, JPEG, FausseSession, Horloge, ReponseBrute, domaine

ARK = "ark:/78665/2023531"


def site(url: str) -> ReponseBrute | None:
    if url.endswith("robots.txt"):
        return None
    if url.endswith("/manifest"):
        return ReponseBrute(content=(FIXTURES / "manifeste_2023531.json").read_bytes())
    return ReponseBrute(content=JPEG)


def telecharger(
    dossier: Path,
    repondre: Callable[[str], ReponseBrute | None] = site,
    registres: list[Query] | None = None,
    plafond: int = 10**9,
) -> tuple[bool, FausseSession]:
    horloge = Horloge()
    session = FausseSession(repondre, horloge)
    client = Client(
        {HOTE: domaine()}, dossier, session=session, dormir=horloge.dormir, horloge=horloge
    )
    with File(dossier / "queue.db") as file:
        succes = asyncio.run(
            cli.fetch(
                file,
                Stockage(dossier, plafond),
                client,
                BasRhin(client),
                [Query(arks=(ARK,))] if registres is None else registres,
            )
        )
    return succes, session


def compter(dossier: Path) -> dict[Etat, int]:
    with File(dossier / "queue.db") as file:
        return {etat: n for etat, n in file.compter().items() if n}


@pytest.fixture
def faux_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        cli, "transcrire", lambda *_: Transcription("L'an mil", 0.5, Moteur.KRAKEN, "essai")
    )


@pytest.mark.usefixtures("faux_ocr")
def test_chaine_complete(tmp_path: Path) -> None:
    succes, session = telecharger(tmp_path)
    assert succes
    assert len(session.appels) == 11  # robots.txt, manifeste, 9 images
    stockage = Stockage(tmp_path)
    with File(tmp_path / "queue.db") as file:
        assert cli.transcribe(file, stockage, None)
        assert cli.verify(file, stockage)
        assert cli.purge(file, stockage)
        assert cli.verify(file, stockage)  # toujours cohérent après la purge
    assert compter(tmp_path) == {Etat.OK: 9}
    assert not list(stockage.raw.rglob("*.jpg"))
    fichiers = list(stockage.md.rglob("*.md"))
    assert len(fichiers) == 9
    assert all(lire(f.read_bytes())[0].diffusion == "publiable" for f in fichiers)

    # Nouveau passage sur le même registre : aucune image re-téléchargée.
    succes, session = telecharger(tmp_path)
    assert succes
    assert not [url for url in session.urls if url.endswith(".jpg")]


def test_blocage_en_cours_de_route(tmp_path: Path) -> None:
    def repondre(url: str) -> ReponseBrute | None:
        return ReponseBrute(content=ANUBIS) if "_4.jpg" in url else site(url)

    succes, session = telecharger(tmp_path, repondre)
    assert not succes
    assert compter(tmp_path) == {Etat.FETCHED: 3, Etat.BLOCKED: 1, Etat.PENDING: 5}
    assert "_4.jpg" in session.urls[-1]  # plus rien après le blocage


def test_echec_isole_n_arrete_pas_le_lot(tmp_path: Path) -> None:
    def repondre(url: str) -> ReponseBrute | None:
        return ReponseBrute(content=JPEG[:-2]) if "_4.jpg" in url else site(url)

    assert telecharger(tmp_path, repondre)[0]
    assert compter(tmp_path) == {Etat.FETCHED: 8, Etat.FAILED: 1}


def test_disque_plein_puis_reprise(tmp_path: Path) -> None:
    assert not telecharger(tmp_path, plafond=len(JPEG) * 2)[0]
    assert compter(tmp_path) == {Etat.FETCHED: 2, Etat.PENDING: 7}
    succes, session = telecharger(tmp_path, registres=[])
    assert succes
    assert len(session.appels) == 8  # robots.txt et les 7 images manquantes


@pytest.mark.parametrize(
    ("erreur", "succes", "attendu"),
    [
        (ErreurOcr("page illisible"), True, {Etat.FAILED: 9}),
        (MoteurAbsent("kraken"), False, {Etat.FETCHED: 9}),
    ],
)
def test_echec_ocr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    erreur: Exception,
    succes: bool,
    attendu: dict[Etat, int],
) -> None:
    def echouer(*_: object) -> Transcription:
        raise erreur

    monkeypatch.setattr(cli, "transcrire", echouer)
    telecharger(tmp_path)
    with File(tmp_path / "queue.db") as file:
        assert cli.transcribe(file, Stockage(tmp_path), None) is succes
        assert {e: n for e, n in file.compter().items() if n} == attendu
        file.relancer(Etat.FAILED)
    # Les images sont encore là : la relance ne les redemande pas.
    assert telecharger(tmp_path, registres=[])[1].appels == []
    assert compter(tmp_path) == {Etat.FETCHED: 9}


@pytest.mark.usefixtures("faux_ocr")
def test_verify_signale_un_md_orphelin(tmp_path: Path) -> None:
    telecharger(tmp_path)
    stockage = Stockage(tmp_path)
    with File(tmp_path / "queue.db") as file:
        cli.transcribe(file, stockage, None)
        (stockage.md / "perdu.md").write_text("x")
        assert not cli.verify(file, stockage)


def test_un_seul_processus_par_etage(tmp_path: Path) -> None:
    with (
        etage_exclusif(tmp_path / "fetch.lock"),
        etage_exclusif(tmp_path / "transcribe.lock"),
        pytest.raises(EtageOccupe),
        etage_exclusif(tmp_path / "fetch.lock"),
    ):
        pass
    with etage_exclusif(tmp_path / "fetch.lock"):  # libéré
        pass


def test_lecture_du_registre() -> None:
    assert cli.lire_registre(f"{ARK}=1-13") == Query(arks=(ARK,), page_min=1, page_max=13)
    assert cli.lire_registre(ARK) == Query(arks=(ARK,))
    with pytest.raises(SystemExit):
        cli.main(["fetch", "67", "--registre", "https://exemple.fr"])


@pytest.mark.usefixtures("faux_ocr")
def test_commandes_en_ligne(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Passe par ``main`` pour chaque commande, comme l'utilisateur."""

    def client_simule(domaines: dict[str, Domaine], dossier: Path) -> Client:
        horloge = Horloge()
        session = FausseSession(site, horloge)
        return Client(domaines, dossier, session=session, dormir=horloge.dormir, horloge=horloge)

    monkeypatch.setattr(cli, "Client", client_simule)
    base = ["--data", str(tmp_path)]
    assert cli.main([*base, "fetch", "67", "--registre", f"{ARK}=1-3"]) == 0
    assert cli.main([*base, "transcribe", "67"]) == 0
    assert cli.main([*base, "verify", "67"]) == 0
    assert cli.main([*base, "purge", "67"]) == 0
    assert cli.main([*base, "report", "67"]) == 0
    assert "ok           3" in capsys.readouterr().out
    with etage_exclusif(tmp_path / "67" / "fetch.lock"):
        assert cli.main([*base, "fetch", "67", "--relancer"]) == 1
