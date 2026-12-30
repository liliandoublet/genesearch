"""Transcription : pré-traitement commun, puis Tesseract (imprimé) ou Kraken (manuscrit).

Les deux moteurs sont lancés en ligne de commande, dans un processus à part. Aucun seuil de
confiance n'écarte une page : le score sert seulement à pondérer la recherche.
"""

import csv
import io
import logging
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import cv2
import numpy as np

from core.modeles import TypeDocument

journal = logging.getLogger("genesearch.ocr")

ANGLE_MAX = 5.0
DELAI_OCR = 1800.0


class Moteur(StrEnum):
    """Moteur de transcription."""

    TESSERACT = "tesseract"
    KRAKEN = "kraken"


_IMPRIMES = frozenset({TypeDocument.RECENSEMENT, TypeDocument.TABLE_DECENNALE})


class ErreurOcr(Exception):
    """Image illisible, moteur absent ou en échec."""


class MoteurAbsent(ErreurOcr):
    """Moteur ou modèle manquant : aucune page ne peut être traitée."""


@dataclass(frozen=True)
class Transcription:
    """Texte brut d'une page et confiance moyenne, entre 0 et 1."""

    texte: str
    confiance: float
    moteur: Moteur
    modele: str


def choisir_moteur(type_: TypeDocument) -> Moteur:
    """Kraken pour tout type manuscrit ; Tesseract seulement pour les types imprimés."""
    return Moteur.TESSERACT if type_ in _IMPRIMES else Moteur.KRAKEN


def mesurer_inclinaison(gris: np.ndarray) -> float:
    """Angle de correction en degrés : celui qui sépare le mieux les lignes d'écriture."""
    echelle = min(1.0, 1000 / max(gris.shape))
    petite = cv2.resize(gris, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_AREA)
    hauteur, largeur = petite.shape
    # Le centre seul : les bords noirs des microfilms fausseraient la mesure.
    centre = petite[hauteur // 8 : hauteur - hauteur // 8, largeur // 8 : largeur - largeur // 8]
    encre = cv2.adaptiveThreshold(
        centre, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 15
    )

    def nettete(angle: float) -> float:
        lignes = _tourner(encre, angle, fond=0).sum(axis=1, dtype=np.float64)
        return float(np.square(np.diff(lignes)).sum())

    reference = nettete(0.0)
    grossier = max(np.arange(-ANGLE_MAX, ANGLE_MAX + 0.1, 0.5), key=nettete)
    fin = float(max(np.arange(grossier - 0.4, grossier + 0.41, 0.1), key=nettete))
    # Sans gain net, mieux vaut ne pas toucher à la page.
    return round(fin, 1) if nettete(fin) > reference * 1.05 else 0.0


def pretraiter(contenu: bytes) -> np.ndarray:
    """Niveaux de gris, redressement, puis suréchantillonnage par deux."""
    gris = cv2.imdecode(np.frombuffer(contenu, np.uint8), cv2.IMREAD_GRAYSCALE)
    if gris is None:
        raise ErreurOcr("image illisible")
    angle = mesurer_inclinaison(gris)
    if angle:
        gris = _tourner(gris, angle, fond=int(np.median(gris)))
    return cv2.resize(gris, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)


def transcrire(
    image: Path, type_: TypeDocument, modele_kraken: Path | None = None
) -> Transcription:
    """Transcrit une image brute avec le moteur imposé par le type de document."""
    moteur = choisir_moteur(type_)
    if moteur is Moteur.KRAKEN and (modele_kraken is None or not modele_kraken.exists()):
        raise MoteurAbsent(f"modèle Kraken nécessaire pour un type manuscrit : {modele_kraken}")
    with tempfile.TemporaryDirectory(prefix="genesearch-") as dossier:
        entree = Path(dossier) / "page.png"
        succes, png = cv2.imencode(".png", pretraiter(image.read_bytes()))
        if not succes:
            raise ErreurOcr("échec de l'écriture de l'image pré-traitée")
        entree.write_bytes(png.tobytes())
        if moteur is Moteur.TESSERACT:
            sortie = _executer(["tesseract", str(entree), "stdout", "-l", "fra", "tsv"])
            texte, confiance = lire_tsv(sortie)
            return Transcription(texte, confiance, moteur, "fra")
        alto = Path(dossier) / "page.xml"
        _executer(
            [
                *("kraken", "--alto", "-i", str(entree), str(alto)),
                *("segment", "--baseline", "ocr", "--model", str(modele_kraken)),
            ]
        )
        if not alto.exists():
            raise ErreurOcr("Kraken n'a produit aucun résultat")
        texte, confiance = lire_alto(alto.read_bytes())
        return Transcription(texte, confiance, moteur, modele_kraken.stem)


def lire_tsv(sortie: str) -> tuple[str, float]:
    """Texte et confiance moyenne d'une sortie TSV de Tesseract."""
    lignes: dict[tuple[str, ...], list[str]] = {}
    scores = []
    for mot in csv.DictReader(io.StringIO(sortie), delimiter="\t", quoting=csv.QUOTE_NONE):
        if mot["level"] != "5" or not mot["text"].strip():
            continue
        cle = (mot["block_num"], mot["par_num"], mot["line_num"])
        lignes.setdefault(cle, []).append(mot["text"])
        scores.append(float(mot["conf"]) / 100)
    return "\n".join(" ".join(mots) for mots in lignes.values()), _moyenne(scores)


def lire_alto(contenu: bytes) -> tuple[str, float]:
    """Texte et confiance moyenne d'un fichier ALTO de Kraken."""
    lignes, scores = [], []
    for ligne in ET.fromstring(contenu).iterfind(".//{*}TextLine"):
        morceaux = []
        for element in ligne:
            nom = element.tag.rpartition("}")[2]
            if nom == "SP":
                morceaux.append(" ")
            elif nom == "String":
                morceaux.append(element.get("CONTENT", ""))
                if (score := element.get("WC")) is not None:
                    scores.append(float(score))
        if texte := "".join(morceaux).strip():
            lignes.append(texte)
    return "\n".join(lignes), _moyenne(scores)


def _tourner(image: np.ndarray, angle: float, fond: int) -> np.ndarray:
    hauteur, largeur = image.shape
    rotation = cv2.getRotationMatrix2D((largeur / 2, hauteur / 2), float(angle), 1.0)
    return cv2.warpAffine(
        image, rotation, (largeur, hauteur), flags=cv2.INTER_LINEAR, borderValue=fond
    )


def _moyenne(scores: Sequence[float]) -> float:
    return min(1.0, max(0.0, sum(scores) / len(scores))) if scores else 0.0


def _executer(commande: list[str]) -> str:
    try:
        resultat = subprocess.run(
            commande, capture_output=True, encoding="utf-8", errors="replace", timeout=DELAI_OCR
        )
    except FileNotFoundError as erreur:
        raise MoteurAbsent(f"{commande[0]} n'est pas installé") from erreur
    except subprocess.TimeoutExpired as erreur:
        raise ErreurOcr(f"{commande[0]} : délai dépassé") from erreur
    # Kraken écrit ses avertissements sur la sortie standard.
    sortie = resultat.stdout + resultat.stderr
    # Il saute une ligne dont le contour est invalide et lit le reste de la page.
    if perdues := sortie.count("Polygonizer failed"):
        journal.warning("%s : %d ligne(s) ignorée(s), contour invalide", commande[0], perdues)
    if resultat.returncode != 0:
        raise ErreurOcr(f"{commande[0]} : {sortie.strip()[-500:]}")
    return resultat.stdout
