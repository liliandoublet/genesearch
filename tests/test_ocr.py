"""Tests de l'OCR : routage, pré-traitement et lecture des sorties des moteurs."""

import shutil
import stat
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from core.modeles import TypeDocument
from core.ocr import (
    ErreurOcr,
    Moteur,
    MoteurAbsent,
    choisir_moteur,
    lire_alto,
    lire_tsv,
    mesurer_inclinaison,
    pretraiter,
    transcrire,
    trouver_reliure,
)

ALTO = b"""<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page><PrintSpace><TextBlock>
<TextLine><Shape/><String CONTENT="L'an" WC="0.8"/><SP/><String CONTENT="mil" WC="0.6"/></TextLine>
<TextLine><String CONTENT=""/></TextLine>
<TextLine><String CONTENT="huit &amp; cent" WC="0.4"/></TextLine>
</TextBlock></PrintSpace></Page></Layout></alto>"""


def page(angle: float = 0.0) -> np.ndarray:
    """Page blanche portant douze lignes de texte, inclinée de ``angle`` degrés."""
    image = np.full((900, 1200), 235, np.uint8)
    for n in range(12):
        cv2.putText(
            image,
            "Table des actes de naissance",
            (120 + n * 37 % 100, 140 + n * 55),
            cv2.FONT_HERSHEY_DUPLEX,
            1.4,
            20,
            2,
            cv2.LINE_AA,
        )
    rotation = cv2.getRotationMatrix2D((600, 450), angle, 1.0)
    return cv2.warpAffine(image, rotation, (1200, 900), borderValue=235)


def jpeg(image: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", image)[1].tobytes()


def test_tesseract_jamais_sur_un_type_manuscrit() -> None:
    choix = {type_: choisir_moteur(type_) for type_ in TypeDocument}
    assert {t for t, m in choix.items() if m is Moteur.TESSERACT} == {
        TypeDocument.RECENSEMENT,
        TypeDocument.TABLE_DECENNALE,
    }


@pytest.mark.parametrize("angle", [-3.0, -1.2, 0.0, 0.8, 4.0])
def test_inclinaison_mesuree(angle: float) -> None:
    assert mesurer_inclinaison(page(angle)) == pytest.approx(-angle, abs=0.3)


def test_page_vide_non_tournee() -> None:
    assert mesurer_inclinaison(np.full((900, 1200), 200, np.uint8)) == 0.0


def test_pretraitement_gris_et_double_taille() -> None:
    couleur = cv2.cvtColor(page(2.0), cv2.COLOR_GRAY2BGR)
    (resultat,) = pretraiter(jpeg(couleur))
    assert resultat.shape == (1800, 2400)
    assert abs(mesurer_inclinaison(resultat)) <= 0.3


def double_page(angle: float = 0.0) -> np.ndarray:
    """Vue de microfilm : fond noir, deux pages côte à côte et une reliure sombre décalée."""
    vue = np.full((1100, 2600), 10, np.uint8)
    vue[100:1000, 80:1280] = page()
    vue[100:1000, 1280:2480] = page()
    vue[100:1000, 1274:1286] = 40
    rotation = cv2.getRotationMatrix2D((1300, 550), angle, 1.0)
    return cv2.warpAffine(vue, rotation, (2600, 1100), borderValue=10)


def test_reliure_trouvee() -> None:
    assert trouver_reliure(double_page()) == pytest.approx(1280, abs=8)


def test_filet_de_tableau_ignore() -> None:
    vue = double_page()
    vue[100:1000, 1660:1666] = 0  # plus sombre que la reliure
    assert trouver_reliure(vue) == pytest.approx(1280, abs=8)


def test_pas_de_reliure_sur_une_page_simple() -> None:
    assert trouver_reliure(page()) is None
    assert trouver_reliure(np.full((900, 1200), 10, np.uint8)) is None
    vue = np.full((1100, 2600), 10, np.uint8)
    vue[100:1000, 200:1000] = page()[:, 200:1000]
    assert trouver_reliure(vue) is None


@pytest.mark.parametrize("angle", [0.0, 1.5])
def test_double_page_coupee_en_deux(angle: float) -> None:
    gauche, droite = pretraiter(jpeg(double_page(angle)))
    assert gauche.shape[1] == pytest.approx(2560, abs=30)
    assert gauche.shape[1] + droite.shape[1] == 5200


def test_image_illisible() -> None:
    with pytest.raises(ErreurOcr):
        pretraiter(b"pas une image")


def test_lecture_alto() -> None:
    texte, scores = lire_alto(ALTO)
    assert texte == "L'an mil\nhuit & cent"
    assert scores == [0.8, 0.6, 0.4]


def test_lecture_tsv_vide() -> None:
    entete = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight"
    assert lire_tsv(f"{entete}\tconf\ttext\n") == ("", [])


def test_manuscrit_sans_modele_refuse(tmp_path: Path) -> None:
    with pytest.raises(MoteurAbsent, match="modèle Kraken"):
        transcrire(tmp_path / "a.jpg", TypeDocument.NAISSANCE)


@pytest.mark.skipif(sys.platform == "win32", reason="script shell")
def test_kraken_lance_sur_l_image_pretraitee(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Faux Kraken : vérifie l'appel, pas la qualité du vrai moteur."""
    (tmp_path / "alto.xml").write_bytes(ALTO)
    faux = tmp_path / "kraken"
    faux.write_text(
        f'#!/bin/sh\necho "$@" >> {tmp_path}/appel\nshift\n'
        f'while [ "$1" = -i ]; do cp {tmp_path}/alto.xml "$3"; shift 3; done\n'
        'echo "Polygonizer failed on line 0"\n',
        encoding="utf-8",
    )
    faux.chmod(faux.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    (tmp_path / "a.jpg").write_bytes(jpeg(double_page()))
    modele = tmp_path / "francais.mlmodel"
    modele.touch()
    resultat = transcrire(tmp_path / "a.jpg", TypeDocument.PAROISSIAL, modele)
    assert (resultat.moteur, resultat.modele) == (Moteur.KRAKEN, "francais")
    assert resultat.texte == "L'an mil\nhuit & cent\n\nL'an mil\nhuit & cent"  # gauche, droite
    assert resultat.confiance == pytest.approx(0.6)
    assert "1 ligne(s) ignorée(s)" in caplog.text
    (appel,) = (tmp_path / "appel").read_text().splitlines()  # un seul lancement
    assert "segment --baseline ocr --model" in appel


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract non installé")
def test_tesseract_reel_sur_une_page_inclinee(tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(jpeg(page(2.0)))
    resultat = transcrire(tmp_path / "a.jpg", TypeDocument.TABLE_DECENNALE)
    assert resultat.moteur is Moteur.TESSERACT
    assert resultat.texte.lower().count("naissance") >= 10
    assert 0.5 < resultat.confiance <= 1.0
