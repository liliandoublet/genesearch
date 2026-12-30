"""Tests de la file, du Markdown, du stockage, de la reprise et de la purge."""

import os
import signal
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from core.md import (
    COTE_ABSENTE,
    Diffusion,
    Frontmatter,
    MdInvalide,
    calculer_diffusion,
    composer,
    lire,
)
from core.modeles import Item, TypeDocument
from core.queue import Etat, File, Page, TransitionImpossible
from core.store import DisquePlein, ImageInvalide, Stockage, purger, reprendre, valider
from outils import JPEG, item

JOUR = date(2026, 12, 30)


@pytest.fixture
def file(tmp_path: Path) -> Iterator[File]:
    with File(tmp_path / "queue.db") as file:
        yield file


@pytest.fixture
def stockage(tmp_path: Path) -> Stockage:
    return Stockage(tmp_path)


def rediger(item_: Item, texte: str = "L'an mil huit cent dix") -> bytes:
    entete = Frontmatter.depuis(
        item_, capture=JOUR, moteur="kraken", modele="essai", confiance=0.62
    )
    return composer(entete, texte)


def avancer(file: File, stockage: Stockage, vers: Etat) -> Page:
    """Mène la page 1 jusqu'à l'état demandé."""
    file.ajouter([item()])
    (page,) = file.pages(Etat.PENDING)
    file.changer(page, Etat.FETCHED, raw_sha256=stockage.ecrire_raw(page.item, JPEG))
    if vers is not Etat.FETCHED:
        md = stockage.ecrire_md(page.item, rediger(page.item))
        file.changer(page, Etat.TRANSCRIBED, md_sha256=md)
    if vers is Etat.OK:
        assert valider(file, stockage) == (1, [])
    return page


# --- file ---


def test_ajout_idempotent(file: File) -> None:
    assert file.ajouter(item(n) for n in range(1, 4)) == (3, [])
    assert file.ajouter(item(n) for n in range(1, 5)) == (1, [])
    assert file.compter()[Etat.PENDING] == 4


def test_page_deja_ok_jamais_remise_en_attente(file: File, stockage: Stockage) -> None:
    avancer(file, stockage, Etat.OK)
    purger(file, stockage)
    assert file.ajouter([item()]) == (0, [])
    reprendre(file, stockage)
    assert file.pages(Etat.PENDING) == []


def test_image_renommee_signalee_sans_ecrasement(file: File) -> None:
    file.ajouter([item()])
    ajouts, ecarts = file.ajouter([item(fichier="AUTRE_1")])
    assert (ajouts, [e.fichier for e in ecarts]) == (0, ["AUTRE_1"])
    assert file.pages(Etat.PENDING)[0].item.fichier == "FRAD067_0098NUM97001010_1"


def test_meme_cote_sur_deux_registres(file: File) -> None:
    """Une table cantonale peut porter la même cote sous plusieurs communes."""
    autre = item(cote="4 E 900 /16", ark="ark:/78665/2004612")
    assert file.ajouter([item(cote="4 E 900 /16"), autre])[0] == 2


def test_transitions_interdites(file: File) -> None:
    file.ajouter([item()])
    (page,) = file.pages(Etat.PENDING)
    with pytest.raises(TransitionImpossible):
        file.changer(page, Etat.OK)
    (copie,) = file.pages(Etat.PENDING)
    file.changer(page, Etat.BLOCKED, erreur="HTTP 403")
    with pytest.raises(TransitionImpossible):  # déjà déplacée entre-temps
        file.changer(copie, Etat.FAILED)
    with pytest.raises(ValueError):
        file.relancer(Etat.OK)
    assert file.relancer(Etat.BLOCKED) == 1


def test_etat_fetched_exige_une_empreinte(file: File) -> None:
    file.ajouter([item()])
    with pytest.raises(sqlite3.IntegrityError):
        file.changer(file.pages(Etat.PENDING)[0], Etat.FETCHED)


# --- markdown ---


def test_md_aller_retour() -> None:
    contenu = rediger(item(cote="3 E 487 /9"), "ligne 1\n---\nligne : 2")
    entete, texte = lire(contenu)
    assert (entete.cote, entete.type, entete.page) == ("3 E 487 /9", TypeDocument.DECES, 1)
    assert entete.capture == JOUR
    assert texte == "ligne 1\n---\nligne : 2"


def test_md_cote_absente_et_texte_vide_acceptes() -> None:
    entete, texte = lire(rediger(item(), ""))
    assert (entete.cote, texte) == (COTE_ABSENTE, "")


@pytest.mark.parametrize("champ", list(Frontmatter.model_fields))
def test_md_refuse_si_un_champ_manque(champ: str) -> None:
    lignes = rediger(item()).decode().splitlines(keepends=True)
    ampute = "".join(ligne for ligne in lignes if not ligne.startswith(f"{champ}:"))
    with pytest.raises(MdInvalide):
        lire(ampute.encode())


@pytest.mark.parametrize("contenu", [b"", b"texte", b"---\ncote: x\n", b"---\n[\n---\n", b"\xff"])
def test_md_illisible(contenu: bytes) -> None:
    with pytest.raises(MdInvalide):
        lire(contenu)


@pytest.mark.parametrize(
    ("type_", "annee_fin", "attendu"),
    [
        (TypeDocument.NAISSANCE, 1925, Diffusion.PUBLIABLE),
        (TypeDocument.NAISSANCE, 1926, Diffusion.INTERNE),
        (TypeDocument.MARIAGE, 1950, Diffusion.PUBLIABLE),
        (TypeDocument.MARIAGE, 1951, Diffusion.INTERNE),
        (TypeDocument.DECES, 2000, Diffusion.PUBLIABLE),
        (TypeDocument.DECES, 2001, Diffusion.INTERNE),
        (TypeDocument.RECENSEMENT, 1946, Diffusion.INTERNE),
        (TypeDocument.PAROISSIAL, 1778, Diffusion.PUBLIABLE),
        (TypeDocument.PAROISSIAL, None, Diffusion.INTERNE),
    ],
)
def test_diffusion(type_: TypeDocument, annee_fin: int | None, attendu: Diffusion) -> None:
    assert calculer_diffusion(type_, annee_fin, JOUR) is attendu


# --- stockage et purge ---


@pytest.mark.parametrize("contenu", [b"", JPEG[:-2], b"<html>" + JPEG, JPEG[:100] + b"\xff\xd9"])
def test_image_invalide_non_ecrite(stockage: Stockage, contenu: bytes) -> None:
    with pytest.raises(ImageInvalide):
        stockage.ecrire_raw(item(), contenu)
    assert not stockage.raw.exists()


def test_plafond_disque(tmp_path: Path) -> None:
    stockage = Stockage(tmp_path, plafond=len(JPEG) * 2)
    stockage.ecrire_raw(item(1), JPEG)
    stockage.exiger_place()
    stockage.ecrire_raw(item(2), JPEG)
    with pytest.raises(DisquePlein):
        stockage.exiger_place()


def test_md_d_une_autre_page_refuse(stockage: Stockage) -> None:
    with pytest.raises(MdInvalide):
        stockage.ecrire_md(item(2), rediger(item(1)))


def test_purge_apres_validation(file: File, stockage: Stockage) -> None:
    avancer(file, stockage, Etat.OK)
    assert purger(file, stockage) == (1, len(JPEG), [])
    assert not stockage.chemin_raw(item()).exists()
    assert stockage.chemin_md(item()).exists()
    assert purger(file, stockage) == (0, 0, [])


@pytest.mark.parametrize("etat", [Etat.FETCHED, Etat.TRANSCRIBED])
def test_purge_ignore_les_pages_non_ok(file: File, stockage: Stockage, etat: Etat) -> None:
    avancer(file, stockage, etat)
    assert purger(file, stockage) == (0, 0, [])
    assert stockage.chemin_raw(item()).exists()


@pytest.mark.parametrize("degat", ["md_absent", "md_modifie", "raw_modifie"])
def test_purge_garde_l_image_au_moindre_defaut(file: File, stockage: Stockage, degat: str) -> None:
    avancer(file, stockage, Etat.OK)
    raw, md = stockage.chemin_raw(item()), stockage.chemin_md(item())
    if degat == "md_absent":
        md.unlink()
    elif degat == "md_modifie":
        md.write_bytes(rediger(item(), "autre texte"))
    else:
        raw.write_bytes(JPEG + b"\x00")
    supprimees, _, defauts = purger(file, stockage)
    assert (supprimees, len(defauts)) == (0, 1)
    assert raw.exists()


def test_purge_interrompue_reprise(file: File, stockage: Stockage) -> None:
    avancer(file, stockage, Etat.OK)
    stockage.chemin_raw(item()).unlink()  # arrêt avant l'enregistrement en base
    assert purger(file, stockage) == (0, 0, [])
    assert file.pages(Etat.OK)[0].purge is not None


def test_validation_refuse_un_md_absent(file: File, stockage: Stockage) -> None:
    avancer(file, stockage, Etat.TRANSCRIBED)
    stockage.chemin_md(item()).unlink()
    validees, defauts = valider(file, stockage)
    assert (validees, defauts[0][1]) == (0, "MD absent")


# --- reprise ---


def test_image_deja_sur_disque_adoptee(file: File, stockage: Stockage) -> None:
    """Arrêt entre l'écriture du fichier et son enregistrement en base."""
    file.ajouter([item(1), item(2)])
    empreinte = stockage.ecrire_raw(item(1), JPEG)
    stockage.chemin_raw(item(2)).write_bytes(JPEG[:-2])  # tronquée : à re-télécharger
    reprendre(file, stockage)
    (adoptee,) = file.pages(Etat.FETCHED)
    assert (adoptee.item.page, adoptee.raw_sha256) == (1, empreinte)
    assert adoptee.capture is not None
    assert [page.item.page for page in file.pages(Etat.PENDING)] == [2]


def test_fichier_provisoire_nettoye(file: File, stockage: Stockage) -> None:
    provisoire = stockage.chemin_raw(item()).with_suffix(".jpg.part")
    provisoire.parent.mkdir(parents=True)
    provisoire.write_bytes(JPEG[:50])
    reprendre(file, stockage)
    assert not provisoire.exists()


def test_image_brute_disparue_remise_en_attente(file: File, stockage: Stockage) -> None:
    avancer(file, stockage, Etat.FETCHED)
    stockage.chemin_raw(item()).unlink()
    reprendre(file, stockage)
    assert len(file.pages(Etat.PENDING)) == 1


@pytest.mark.skipif(sys.platform == "win32", reason="SIGKILL n'existe pas sous Windows")
def test_kill_9_sans_doublon_ni_trou(tmp_path: Path) -> None:
    total, arrets = 150, 5
    with File(tmp_path / "queue.db") as file:
        file.ajouter(item(n) for n in range(1, total + 1))
    racine = Path(__file__).parent
    chemins = os.pathsep.join([str(racine.parent), str(racine)])
    commande = [sys.executable, str(racine / "worker_fetch.py"), str(tmp_path)]
    environnement = os.environ | {"PYTHONPATH": chemins}
    journal = tmp_path / "requetes.log"

    def requetes() -> list[str]:
        return journal.read_text().split() if journal.exists() else []

    for _ in range(arrets):
        avant = len(requetes())
        processus = subprocess.Popen(commande, env=environnement)
        limite = time.monotonic() + 20
        while len(requetes()) < avant + 10 and time.monotonic() < limite:
            time.sleep(0.003)
        assert processus.poll() is None, "le processus devait être tué en plein travail"
        processus.send_signal(signal.SIGKILL)
        processus.wait()
    subprocess.run(commande, env=environnement, check=True, timeout=60)

    with File(tmp_path / "queue.db") as file:
        assert file.compter()[Etat.FETCHED] == total  # aucun trou
        pages = [page.item.page for page in file.pages(Etat.FETCHED)]
        assert len(set(pages)) == total  # aucun doublon
        assert valider(file, Stockage(tmp_path)) == (0, [])
    assert len(list((tmp_path / "raw").rglob("*.jpg"))) == total
    assert not list((tmp_path / "raw").rglob("*.part"))
    # Seule la page en cours au moment d'un arrêt peut être redemandée.
    assert sum(Counter(requetes()).values()) <= total + arrets
