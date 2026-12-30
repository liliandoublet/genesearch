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
            (180, 140 + n * 55),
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
    resultat = pretraiter(jpeg(couleur))
    assert resultat.shape == (1800, 2400)
    assert abs(mesurer_inclinaison(resultat)) <= 0.3


def test_image_illisible() -> None:
    with pytest.raises(ErreurOcr):
        pretraiter(b"pas une image")


def test_lecture_alto() -> None:
    texte, confiance = lire_alto(ALTO)
    assert texte == "L'an mil\nhuit & cent"
    assert confiance == pytest.approx(0.6)


def test_lecture_tsv_vide() -> None:
    entete = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight"
    assert lire_tsv(f"{entete}\tconf\ttext\n") == ("", 0.0)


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
        f'#!/bin/sh\necho "$@" > {tmp_path}/appel\ncp {tmp_path}/alto.xml "$4"\n'
        'echo "Polygonizer failed on line 0" >&2\n',
        encoding="utf-8",
    )
    faux.chmod(faux.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    (tmp_path / "a.jpg").write_bytes(jpeg(page()))
    modele = tmp_path / "francais.mlmodel"
    modele.touch()
    resultat = transcrire(tmp_path / "a.jpg", TypeDocument.PAROISSIAL, modele)
    assert (resultat.moteur, resultat.modele) == (Moteur.KRAKEN, "francais")
    assert resultat.texte.startswith("L'an mil")
    assert "1 ligne(s) ignorée(s)" in caplog.text
    assert "segment --baseline ocr --model" in (tmp_path / "appel").read_text()


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract non installé")
def test_tesseract_reel_sur_une_page_inclinee(tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(jpeg(page(2.0)))
    resultat = transcrire(tmp_path / "a.jpg", TypeDocument.TABLE_DECENNALE)
    assert resultat.moteur is Moteur.TESSERACT
    assert resultat.texte.lower().count("naissance") >= 10
    assert 0.5 < resultat.confiance <= 1.0
