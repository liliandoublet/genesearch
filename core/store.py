"""Fichiers d'un département : images brutes, Markdown, reprise après arrêt et purge."""

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

from core.md import MdInvalide, lire
from core.modeles import Item
from core.queue import Etat, File, Page

TAILLE_MIN = 10_000
PLAFOND_RAW = 12 * 10**9


class ImageInvalide(Exception):
    """Le contenu reçu n'est pas un JPEG complet."""


class DisquePlein(Exception):
    """Le plafond de /raw est atteint. Le fetch s'arrête et reprend au passage suivant."""


def verifier_jpeg(contenu: bytes, taille_min: int = TAILLE_MIN) -> None:
    """Refuse une image trop petite, tronquée ou d'un autre format."""
    if len(contenu) < taille_min:
        raise ImageInvalide(f"{len(contenu)} octets, minimum {taille_min}")
    if not contenu.startswith(b"\xff\xd8\xff"):
        raise ImageInvalide("ce n'est pas un JPEG")
    if not contenu.rstrip(b"\x00").endswith(b"\xff\xd9"):
        raise ImageInvalide("JPEG tronqué")


def ecrire_atomique(chemin: Path, contenu: bytes) -> str:
    """Écrit dans un ``.part``, puis le renomme. Renvoie le SHA-256."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.name + ".part")
    with provisoire.open("wb") as fichier:
        fichier.write(contenu)
        fichier.flush()
        os.fsync(fichier.fileno())
    os.replace(provisoire, chemin)
    return hashlib.sha256(contenu).hexdigest()


def sha256(chemin: Path) -> str:
    """Empreinte d'un fichier."""
    with chemin.open("rb") as fichier:
        return hashlib.file_digest(fichier, "sha256").hexdigest()


class Stockage:
    """Arborescence ``data/<dept>`` : ``raw/<ark>/0001.jpg`` et ``md/<ark>/0001.md``."""

    def __init__(self, racine: Path, plafond: int = PLAFOND_RAW) -> None:
        self.raw = racine / "raw"
        self.md = racine / "md"
        self._plafond = plafond

    def chemin_raw(self, item: Item) -> Path:
        return self.raw / _dossier(item) / f"{item.page:04d}.jpg"

    def chemin_md(self, item: Item) -> Path:
        return self.md / _dossier(item) / f"{item.page:04d}.md"

    def exiger_place(self) -> None:
        """Lève ``DisquePlein`` si /raw a atteint son plafond."""
        occupe = sum(f.stat().st_size for f in self.raw.rglob("*") if f.is_file())
        if occupe >= self._plafond:
            raise DisquePlein(f"{occupe} octets dans {self.raw}")

    def ecrire_raw(self, item: Item, contenu: bytes) -> str:
        verifier_jpeg(contenu)
        return ecrire_atomique(self.chemin_raw(item), contenu)

    def ecrire_md(self, item: Item, contenu: bytes) -> str:
        entete, _ = lire(contenu)
        if (entete.dept, entete.ark, entete.page) != (item.dept, item.ark, item.page):
            raise MdInvalide("le frontmatter décrit une autre page")
        return ecrire_atomique(self.chemin_md(item), contenu)


def reprendre(file: File, stockage: Stockage) -> None:
    """Remet la file et le disque d'accord après un arrêt brutal. À appeler avant un fetch.

    Une image déjà sur le disque n'est jamais re-téléchargée ; une image perdue l'est.
    """
    for provisoire in stockage.raw.rglob("*.part"):
        provisoire.unlink()
    for page in file.pages(Etat.PENDING):
        chemin = stockage.chemin_raw(page.item)
        if not chemin.exists():
            continue
        contenu = chemin.read_bytes()
        try:
            verifier_jpeg(contenu)
        except ImageInvalide:
            continue  # sera re-téléchargée et remplacée
        file.changer(
            page,
            Etat.FETCHED,
            raw_sha256=hashlib.sha256(contenu).hexdigest(),
            raw_octets=len(contenu),
            capture=_date_fichier(chemin),
        )
    for page in file.pages(Etat.FETCHED):
        if not stockage.chemin_raw(page.item).exists():
            file.changer(page, Etat.PENDING, erreur="image brute disparue")


def controler(page: Page, stockage: Stockage, *, avec_raw: bool = True) -> str | None:
    """Renvoie le premier défaut d'une page transcrite, ou ``None`` si tout concorde."""
    md, raw = stockage.chemin_md(page.item), stockage.chemin_raw(page.item)
    if not md.exists():
        return "MD absent"
    contenu = md.read_bytes()
    if hashlib.sha256(contenu).hexdigest() != page.md_sha256:
        return "SHA-256 du MD différent"
    try:
        entete, _ = lire(contenu)
    except MdInvalide as erreur:
        return f"MD invalide : {erreur}"
    if (entete.dept, entete.ark, entete.page) != (page.item.dept, page.item.ark, page.item.page):
        return "le MD décrit une autre page"
    if avec_raw and (not raw.exists() or sha256(raw) != page.raw_sha256):
        return "image brute absente ou modifiée"
    return None


def valider(file: File, stockage: Stockage) -> tuple[int, list[tuple[Page, str]]]:
    """Passe à ``ok`` les pages transcrites sans défaut. Renvoie leur nombre et les défauts."""
    validees, defauts = 0, []
    for page in file.pages(Etat.TRANSCRIBED):
        if defaut := controler(page, stockage):
            defauts.append((page, defaut))
        else:
            file.changer(page, Etat.OK)
            validees += 1
    return validees, defauts


def purger(file: File, stockage: Stockage) -> tuple[int, int, list[tuple[Page, str]]]:
    """Supprime les images des pages ``ok``, après un nouveau contrôle complet.

    Renvoie le nombre d'images supprimées, les octets libérés et les défauts. Une page en
    défaut garde son image.
    """
    supprimees, liberes, defauts = 0, 0, []
    for page in file.pages(Etat.OK):
        if page.purge:
            continue
        chemin = stockage.chemin_raw(page.item)
        deja_supprimee = not chemin.exists()  # arrêt entre la suppression et son enregistrement
        if defaut := controler(page, stockage, avec_raw=not deja_supprimee):
            defauts.append((page, defaut))
            continue
        if not deja_supprimee:
            taille = chemin.stat().st_size
            chemin.unlink()
            supprimees += 1
            liberes += taille
        file.marquer_purgee(page)
    return supprimees, liberes, defauts


def _dossier(item: Item) -> str:
    return item.ark.removeprefix("ark:/").replace("/", "_")


def _date_fichier(chemin: Path) -> str:
    return datetime.fromtimestamp(chemin.stat().st_mtime, UTC).isoformat(timespec="seconds")
