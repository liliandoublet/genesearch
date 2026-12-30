"""File d'attente SQLite, une base par département (``data/<dept>/queue.db``).

Une page suit le trajet ``pending -> fetched -> transcribed -> ok``. Le fetch et l'OCR sont deux
processus séparés qui ne partagent que cette base : l'arrêt de l'un ne touche pas l'autre.
``etage_exclusif`` garantit un seul processus par étage.
"""

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from core.modeles import Item


class Etat(StrEnum):
    """État d'une page."""

    PENDING = "pending"
    FETCHED = "fetched"
    TRANSCRIBED = "transcribed"
    OK = "ok"
    FAILED = "failed"
    BLOCKED = "blocked"


# `failed` et `blocked` ne repartent que sur demande explicite (`relancer`).
_TRANSITIONS = {
    Etat.PENDING: {Etat.FETCHED, Etat.FAILED, Etat.BLOCKED},
    Etat.FETCHED: {Etat.TRANSCRIBED, Etat.FAILED, Etat.PENDING},
    Etat.TRANSCRIBED: {Etat.OK, Etat.FAILED, Etat.FETCHED},
    Etat.OK: set(),
    Etat.FAILED: {Etat.PENDING, Etat.FETCHED},
    Etat.BLOCKED: {Etat.PENDING},
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS page (
    id INTEGER PRIMARY KEY,
    dept TEXT NOT NULL,
    ark TEXT NOT NULL,
    page INTEGER NOT NULL CHECK (page >= 1),
    fichier TEXT NOT NULL,
    item TEXT NOT NULL,
    etat TEXT NOT NULL DEFAULT 'pending'
        CHECK (etat IN ('pending', 'fetched', 'transcribed', 'ok', 'failed', 'blocked')),
    raw_sha256 TEXT,
    raw_octets INTEGER,
    capture TEXT,
    md_sha256 TEXT,
    purge TEXT,
    erreur TEXT,
    maj TEXT NOT NULL,
    UNIQUE (dept, ark, page),
    CHECK (etat NOT IN ('fetched', 'transcribed', 'ok') OR raw_sha256 IS NOT NULL),
    CHECK (etat NOT IN ('transcribed', 'ok') OR md_sha256 IS NOT NULL),
    CHECK (purge IS NULL OR etat = 'ok')
) STRICT;
CREATE INDEX IF NOT EXISTS page_etat ON page (etat, id);
"""

_CHAMPS_MODIFIABLES = frozenset({"raw_sha256", "raw_octets", "capture", "md_sha256", "erreur"})


class TransitionImpossible(Exception):
    """Changement d'état interdit, ou page déjà déplacée par un autre processus."""


class Page:
    """Ligne de la file : l'item d'origine et son avancement."""

    def __init__(self, ligne: sqlite3.Row) -> None:
        self.id: int = ligne["id"]
        self.item = Item.model_validate_json(ligne["item"])
        self.etat = Etat(ligne["etat"])
        self.raw_sha256: str | None = ligne["raw_sha256"]
        self.md_sha256: str | None = ligne["md_sha256"]
        self.capture: str | None = ligne["capture"]
        self.purge: str | None = ligne["purge"]
        self.erreur: str | None = ligne["erreur"]


class File:
    """Accès à la file d'un département. S'utilise avec ``with``."""

    def __init__(self, chemin: Path) -> None:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self._base = sqlite3.connect(chemin, timeout=30, isolation_level=None)
        self._base.row_factory = sqlite3.Row
        self._base.execute("PRAGMA journal_mode = WAL")
        self._base.execute("PRAGMA synchronous = FULL")
        self._base.executescript(_SCHEMA)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        type_erreur: type[BaseException] | None,
        erreur: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._base.close()

    def ajouter(self, items: Iterable[Item]) -> tuple[int, list[Item]]:
        """Ajoute les pages nouvelles, sans toucher aux pages connues.

        Renvoie le nombre d'ajouts et les pages dont l'image a changé de nom chez l'éditeur :
        ces écarts sont à signaler, jamais à écraser.
        """
        ajouts, ecarts = 0, []
        self._base.execute("BEGIN IMMEDIATE")
        try:
            for item in items:
                curseur = self._base.execute(
                    "INSERT INTO page (dept, ark, page, fichier, item, maj)"
                    " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (dept, ark, page) DO NOTHING",
                    (
                        item.dept,
                        item.ark,
                        item.page,
                        item.fichier,
                        item.model_dump_json(),
                        _maintenant(),
                    ),
                )
                if curseur.rowcount:
                    ajouts += 1
                    continue
                connu = self._base.execute(
                    "SELECT fichier FROM page WHERE dept = ? AND ark = ? AND page = ?",
                    (item.dept, item.ark, item.page),
                ).fetchone()
                if connu["fichier"] != item.fichier:
                    ecarts.append(item)
        except BaseException:
            self._base.execute("ROLLBACK")
            raise
        self._base.execute("COMMIT")
        return ajouts, ecarts

    def pages(self, etat: Etat, limite: int = -1) -> list[Page]:
        """Pages dans cet état, dans l'ordre d'ajout."""
        lignes = self._base.execute(
            "SELECT * FROM page WHERE etat = ? ORDER BY id LIMIT ?", (etat, limite)
        )
        return [Page(ligne) for ligne in lignes]

    def changer(self, page: Page, vers: Etat, **champs: Any) -> None:
        """Fait passer la page à l'état ``vers`` si elle est toujours dans l'état lu."""
        if vers not in _TRANSITIONS[page.etat]:
            raise TransitionImpossible(f"{page.etat} -> {vers}")
        if inconnus := champs.keys() - _CHAMPS_MODIFIABLES:
            raise ValueError(f"champs non modifiables : {sorted(inconnus)}")
        champs = {"erreur": None, **champs, "etat": vers, "maj": _maintenant()}
        affectations = ", ".join(f"{nom} = ?" for nom in champs)
        curseur = self._base.execute(
            f"UPDATE page SET {affectations} WHERE id = ? AND etat = ?",
            (*champs.values(), page.id, page.etat),
        )
        if curseur.rowcount != 1:
            raise TransitionImpossible(f"page {page.id} : n'est plus à l'état {page.etat}")
        page.etat = vers

    def relancer(self, etat: Etat) -> int:
        """Remet en attente les pages ``failed`` ou ``blocked``. Renvoie leur nombre."""
        if etat not in (Etat.FAILED, Etat.BLOCKED):
            raise ValueError("seules les pages failed ou blocked se relancent")
        return self._base.execute(
            "UPDATE page SET etat = 'pending', erreur = NULL, maj = ? WHERE etat = ?",
            (_maintenant(), etat),
        ).rowcount

    def marquer_purgee(self, page: Page) -> None:
        """Note que l'image brute a été supprimée."""
        self._base.execute(
            "UPDATE page SET purge = ? WHERE id = ? AND etat = 'ok' AND purge IS NULL",
            (_maintenant(), page.id),
        )

    def compter(self) -> dict[Etat, int]:
        """Nombre de pages par état."""
        lignes = self._base.execute("SELECT etat, count(*) AS n FROM page GROUP BY etat")
        comptes = {ligne["etat"]: ligne["n"] for ligne in lignes}
        return {etat: comptes.get(etat, 0) for etat in Etat}


class EtageOccupe(Exception):
    """Un autre processus exécute déjà cet étage pour ce département."""


@contextmanager
def etage_exclusif(chemin: Path) -> Iterator[None]:
    """Verrou tenu par une transaction SQLite : le système le libère même après un kill -9."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(chemin, timeout=0, isolation_level=None)) as base:
        try:
            base.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as erreur:
            raise EtageOccupe(f"{chemin.stem} est déjà en cours") from erreur
        yield


def _maintenant() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
