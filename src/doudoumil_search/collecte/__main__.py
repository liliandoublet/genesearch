"""Commande de collecte : ``python -m doudoumil_search.collecte``.

``registre`` lit et décrit un manifeste ; ``vues`` télécharge des images, uniquement si un
accord écrit est enregistré pour le site (voir :mod:`doudoumil_search.collecte.accords`).
"""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from doudoumil_search.collecte.accords import lire_accord
from doudoumil_search.collecte.client import Client
from doudoumil_search.collecte.lot import charger_registre, collecter, dossier_registre
from doudoumil_search.collecte.manifeste import hote


def lire_intervalle(texte: str) -> range:
    """« 5 » ou « 1-20 »."""
    debut, _, fin = texte.partition("-")
    try:
        numeros = range(int(debut), int(fin or debut) + 1)
    except ValueError:
        numeros = range(0)
    if not numeros or numeros[0] < 1:
        raise argparse.ArgumentTypeError(f"« {texte} » : attendu un numéro ou « 1-20 »")
    return numeros


def main(arguments: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="python -m doudoumil_search.collecte")
    analyseur.add_argument("--donnees", type=Path, default=Path("data"), help="dossier data/")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    decrire = commandes.add_parser("registre", help="décrire un registre")
    telecharger = commandes.add_parser("vues", help="télécharger des vues (accord requis)")
    telecharger.add_argument("--vues", type=lire_intervalle, help="ex. 1-20 ; toutes par défaut")
    for commande in (decrire, telecharger):
        commande.add_argument("manifeste", help="adresse du manifeste IIIF")
    options = analyseur.parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    site = hote(options.manifeste)
    racine = options.donnees / "bronze" / "archives"
    try:
        if options.commande == "registre":
            registre = charger_registre(Client(site), options.manifeste, racine)
            print(f"{registre.titre} : {len(registre.vues)} vues")
            print(f"{registre.attribution}, {registre.licence}")
            for libelle, valeur in registre.metadonnees.items():
                print(f"{libelle} : {valeur}")
            print(registre.url_registre)
            return 0
        accord = lire_accord(options.donnees / "accords.toml", site, date.today())
        client = Client(site, contact=accord.contact, intervalle_s=accord.intervalle_s)
        registre = charger_registre(client, options.manifeste, racine)
        bilan = collecter(client, registre, accord, racine, options.vues)
    except (OSError, RuntimeError, ValueError) as erreur:
        print(f"Arrêt : {erreur}", file=sys.stderr)
        return 1
    print(
        f"{bilan.telechargees} vues téléchargées, {bilan.deja_faites} déjà faites, "
        f"{bilan.restreintes} en accès restreint"
    )
    print(dossier_registre(racine, options.manifeste))
    if bilan.arret:
        print(f"Arrêt : {bilan.arret}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
