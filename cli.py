"""Commandes de la chaîne de numérisation : fetch, transcribe, verify, purge, report.

Chaque commande est un processus indépendant. Elle reprend là où la précédente s'est arrêtée.

    python cli.py fetch 67 --registre ark:/78665/2099051=1-13
    python cli.py transcribe 67 --modele modeles/francais.mlmodel
    python cli.py verify 67
    python cli.py purge 67
"""

import argparse
import asyncio
import logging
import re
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

from adapters.bas_rhin import BasRhin, ManifesteInvalide
from core.antibot import Blocked, RateLimited
from core.client import Client, ErreurHttp
from core.config import DomaineRefuse, charger_domaines
from core.md import Frontmatter, composer
from core.modeles import Adapter, Query
from core.ocr import ErreurOcr, MoteurAbsent, transcrire
from core.queue import EtageOccupe, Etat, File, etage_exclusif
from core.robots import InterditParRobots
from core.store import (
    DisquePlein,
    ImageInvalide,
    Stockage,
    controler,
    purger,
    reprendre,
    sha256,
    valider,
)

journal = logging.getLogger("genesearch")

ADAPTATEURS: dict[str, Callable[[Client], Adapter]] = {"67": BasRhin}
_REGISTRE = re.compile(r"(ark:/\d+/[A-Za-z0-9]+)(?:=(\d+)-(\d+))?")


def lire_registre(texte: str) -> Query:
    """Lit ``ark:/78665/2099051`` ou ``ark:/78665/2099051=1-13``."""
    trouve = _REGISTRE.fullmatch(texte)
    if trouve is None:
        raise argparse.ArgumentTypeError(f"registre illisible : {texte}")
    ark, debut, fin = trouve.groups()
    return Query(arks=(ark,), page_min=int(debut or 1), page_max=int(fin) if fin else None)


async def fetch(
    file: File, stockage: Stockage, client: Client, adaptateur: Adapter, registres: list[Query]
) -> bool:
    """Énumère les registres demandés, puis télécharge toutes les pages en attente.

    Renvoie ``False`` si le traitement s'est arrêté avant la fin. Les pages restantes sont
    reprises au lancement suivant.
    """
    reprendre(file, stockage)
    try:
        for registre in registres:
            items = [item async for item in adaptateur.enumerate(registre)]
            ajouts, ecarts = file.ajouter(items)
            journal.info("%s : %d pages, %d nouvelles", registre.arks[0], len(items), ajouts)
            for item in ecarts:
                journal.warning("%s page %d : image renommée, ignorée", item.ark, item.page)
        for page in file.pages(Etat.PENDING):
            stockage.exiger_place()
            try:
                reponse = await client.get(adaptateur.image_url(page.item))
                empreinte = stockage.ecrire_raw(page.item, reponse.content)
            except (ErreurHttp, ImageInvalide) as erreur:
                journal.error("%s page %d : %s", page.item.ark, page.item.page, erreur)
                file.changer(page, Etat.FAILED, erreur=str(erreur))
                continue
            except Blocked as erreur:
                file.changer(page, Etat.BLOCKED, erreur=str(erreur))
                raise
            file.changer(
                page,
                Etat.FETCHED,
                raw_sha256=empreinte,
                raw_octets=len(reponse.content),
                capture=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            journal.info("%s page %d : téléchargée", page.item.ark, page.item.page)
    except (
        Blocked,
        RateLimited,
        InterditParRobots,
        DomaineRefuse,
        DisquePlein,
        ErreurHttp,
        ManifesteInvalide,
    ) as erreur:
        journal.error("arrêt : %s", erreur)
        return False
    return True


def transcribe(file: File, stockage: Stockage, modele: Path | None) -> bool:
    """Transcrit les pages téléchargées et écrit leur Markdown."""
    for page in file.pages(Etat.FETCHED):
        image = stockage.chemin_raw(page.item)
        try:
            if not image.exists() or sha256(image) != page.raw_sha256:
                raise ErreurOcr("image brute absente ou modifiée")
            resultat = transcrire(image, page.item.type, modele)
        except MoteurAbsent as erreur:
            journal.error("arrêt : %s", erreur)
            return False
        except ErreurOcr as erreur:
            journal.error("%s page %d : %s", page.item.ark, page.item.page, erreur)
            file.changer(page, Etat.FAILED, erreur=str(erreur))
            continue
        assert page.capture is not None
        entete = Frontmatter.depuis(
            page.item,
            capture=date.fromisoformat(page.capture[:10]),
            moteur=resultat.moteur,
            modele=resultat.modele,
            confiance=resultat.confiance,
        )
        empreinte = stockage.ecrire_md(page.item, composer(entete, resultat.texte))
        file.changer(page, Etat.TRANSCRIBED, md_sha256=empreinte)
        journal.info(
            "%s page %d : transcrite, confiance %.2f",
            page.item.ark,
            page.item.page,
            resultat.confiance,
        )
    return True


def verify(file: File, stockage: Stockage) -> bool:
    """Valide les pages transcrites, puis cherche tout écart entre la base et le disque."""
    validees, defauts = valider(file, stockage)
    journal.info("%d pages validées", validees)
    attendus = {stockage.chemin_md(page.item) for page in file.pages(Etat.TRANSCRIBED)}
    for page in file.pages(Etat.OK):
        attendus.add(stockage.chemin_md(page.item))
        if defaut := controler(page, stockage, avec_raw=page.purge is None):
            defauts.append((page, defaut))
    for page, defaut in defauts:
        journal.error("%s page %d : %s", page.item.ark, page.item.page, defaut)
    orphelins = set(stockage.md.rglob("*.md")) - attendus
    for chemin in sorted(orphelins):
        journal.error("%s : MD sans page correspondante", chemin)
    return not defauts and not orphelins


def purge(file: File, stockage: Stockage) -> bool:
    """Supprime les images des pages validées."""
    supprimees, liberes, defauts = purger(file, stockage)
    journal.info("%d images supprimées, %.1f Mo libérés", supprimees, liberes / 1e6)
    for page, defaut in defauts:
        journal.error("%s page %d : %s, image gardée", page.item.ark, page.item.page, defaut)
    return not defauts


def report(file: File) -> bool:
    """Affiche le nombre de pages par état et les erreurs."""
    for etat, nombre in file.compter().items():
        print(f"{etat:<12} {nombre}")
    for etat in (Etat.FAILED, Etat.BLOCKED):
        for page in file.pages(etat):
            print(f"{etat} {page.item.ark} page {page.item.page} : {page.erreur}")
    return True


async def _fetch_reel(file: File, stockage: Stockage, options: argparse.Namespace) -> bool:
    async with Client(charger_domaines(), options.data) as client:
        adaptateur = ADAPTATEURS[options.dept](client)
        return await fetch(file, stockage, client, adaptateur, options.registre)


def main(arguments: list[str] | None = None) -> int:
    """Point d'entrée. Renvoie 0 si tout est traité, 1 en cas d'arrêt ou de défaut."""
    analyseur = argparse.ArgumentParser(description="Chaîne de numérisation des archives")
    analyseur.add_argument("--data", type=Path, default=Path("data"))
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    for nom in ("fetch", "transcribe", "verify", "purge", "report"):
        commande = commandes.add_parser(nom)
        commande.add_argument("dept", choices=sorted(ADAPTATEURS))
        if nom == "fetch":
            commande.add_argument("--registre", type=lire_registre, action="append", default=[])
            commande.add_argument("--relancer", action="store_true", help="reprend les échecs")
        if nom == "transcribe":
            commande.add_argument("--modele", type=Path, help="modèle Kraken")
    options = analyseur.parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    racine = options.data / options.dept
    stockage = Stockage(racine)
    # verify et purge touchent aux mêmes fichiers que transcribe : un seul des trois à la fois.
    etage = "fetch" if options.commande == "fetch" else "transcribe"
    try:
        with File(racine / "queue.db") as file:
            if options.commande == "report":
                return 0 if report(file) else 1
            with etage_exclusif(racine / f"{etage}.lock"):
                if options.commande == "fetch":
                    if options.relancer:
                        file.relancer(Etat.FAILED)
                        file.relancer(Etat.BLOCKED)
                    succes = asyncio.run(_fetch_reel(file, stockage, options))
                elif options.commande == "transcribe":
                    succes = transcribe(file, stockage, options.modele)
                elif options.commande == "verify":
                    succes = verify(file, stockage)
                else:
                    succes = purge(file, stockage)
    except EtageOccupe as erreur:
        journal.error("%s", erreur)
        return 1
    return 0 if succes else 1


if __name__ == "__main__":
    sys.exit(main())
