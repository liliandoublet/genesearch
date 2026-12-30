"""Processus de téléchargement simulé, tué par ``test_kill_9_sans_doublon_ni_trou``."""

import sys
import time
from pathlib import Path

from core.queue import Etat, File
from core.store import Stockage, reprendre
from outils import JPEG

racine = Path(sys.argv[1])
with File(racine / "queue.db") as file:
    stockage = Stockage(racine)
    reprendre(file, stockage)
    for page in file.pages(Etat.PENDING):
        with (racine / "requetes.log").open("a") as journal:
            journal.write(f"{page.item.page}\n")
        time.sleep(0.004)
        empreinte = stockage.ecrire_raw(page.item, JPEG)
        time.sleep(0.004)  # fenêtre entre le fichier et la base
        file.changer(page, Etat.FETCHED, raw_sha256=empreinte, raw_octets=len(JPEG))
