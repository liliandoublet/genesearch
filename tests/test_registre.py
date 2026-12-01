"""Tests du registre des sources : validation des modèles et concordance avec le schéma SQL."""

import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

import doudoumil_search
from doudoumil_search.pivot import Role, Source, TypeActe, fabriquer_id
from doudoumil_search.registre import (
    ActeArchive,
    GroupeArchives,
    Langue,
    LienMentionPersonne,
    MentionArchive,
    PersonneCandidate,
    StatutLien,
)

SCHEMA_SQL = Path(doudoumil_search.__file__).parent / "sql" / "schema.sql"

# Registre réel, vérifié sur archives68.alsace.eu le 17/11/2026 (notice ARK : « Mariages,
# Mittelwihr, 5Mi320/7, 1863-1872, 77 medias »). Le numéro de la vue dans les tests est
# illustratif : la correspondance entre média et numéro de vue n'a pas été vérifiée.
URL_REGISTRE = "https://archives68.alsace.eu/ark:/46858/5zjkf8h67dr9"
URL_VUE = f"{URL_REGISTRE}/be34c120-10b7-4f49-b622-41361dfd5b9e"
GROUPE_ID = fabriquer_id(Source.ARCHIVES, "Archives d'Alsace, site de Colmar", "5Mi320/7")
ACTE_ID = fabriquer_id(Source.ARCHIVES, GROUPE_ID, "12", "1")
MENTION_ID = fabriquer_id(Source.ARCHIVES, ACTE_ID, "epoux")
PERSONNE_ID = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def groupe_valide() -> dict[str, Any]:
    """Champs d'un registre de mariages du Haut-Rhin."""
    return {
        "groupe_id": GROUPE_ID,
        "depot": "Archives d'Alsace, site de Colmar",
        "departement": "68",
        "commune_code_insee": None,
        "commune_label": "Mittelwihr",
        "types_actes": {TypeActe.MARIAGE},
        "annee_debut": 1863,
        "annee_fin": 1872,
        "cote": "5Mi320/7",
        "nombre_vues": 77,
        "url_registre": URL_REGISTRE,
        "url_licence": "https://archives.alsace.eu/media/z21hqaxq/licence-etalab.pdf",
        "licence_consultee_le": date(2026, 11, 17),
        "mention_paternite": "Archives d'Alsace, site de Colmar",
    }


@pytest.fixture
def acte_valide() -> dict[str, Any]:
    """Champs d'un acte de mariage repéré sur la vue 12 du registre."""
    return {
        "acte_id": ACTE_ID,
        "groupe_id": GROUPE_ID,
        "numero_vue": 12,
        "url_vue": URL_VUE,
        "zone_x": 0,
        "zone_y": 840,
        "zone_largeur": 1900,
        "zone_hauteur": 1200,
        "type": TypeActe.MARIAGE,
        "annee": 1865,
        "date_acte": date(1865, 5, 3),
        "lieu_code_insee": None,
        "lieu_label": "Mittelwihr",
        "langue": Langue.FR,
    }


def test_groupe_valide(groupe_valide: dict[str, Any]) -> None:
    groupe = GroupeArchives(**groupe_valide)
    assert groupe.types_actes == frozenset({TypeActe.MARIAGE})


def test_registre_paroissial_mixte(groupe_valide: dict[str, Any]) -> None:
    types = {"bapteme", "mariage", "sepulture"}
    groupe = GroupeArchives(**{**groupe_valide, "types_actes": types})
    assert TypeActe.SEPULTURE in groupe.types_actes


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("types_actes", set()),
        ("types_actes", {"divorce"}),
        ("nombre_vues", 0),
        ("cote", "  "),
        ("mention_paternite", ""),
        ("url_registre", "http://archives68.alsace.eu/ark:/46858/5zjkf8h67dr9"),
        ("url_licence", "https://archives.alsace.eu/licence etalab.pdf"),
        ("departement", "100"),
    ],
)
def test_groupe_champ_invalide(groupe_valide: dict[str, Any], champ: str, valeur: Any) -> None:
    with pytest.raises(ValidationError):
        GroupeArchives(**{**groupe_valide, champ: valeur})


def test_groupe_periode_inversee(groupe_valide: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="annee_debut"):
        GroupeArchives(**{**groupe_valide, "annee_debut": 1873})


def test_acte_valide(acte_valide: dict[str, Any]) -> None:
    acte = ActeArchive(**acte_valide)
    assert acte.langue is Langue.FR


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("numero_vue", 0),
        ("url_vue", None),
        ("url_vue", "archives68.alsace.eu/ark:/46858/5zjkf8h67dr9"),
        ("zone_x", -1),
        ("zone_largeur", 0),
        ("langue", "it"),
    ],
)
def test_acte_champ_invalide(acte_valide: dict[str, Any], champ: str, valeur: Any) -> None:
    with pytest.raises(ValidationError):
        ActeArchive(**{**acte_valide, champ: valeur})


def test_acte_sans_lien_de_source_rejete(acte_valide: dict[str, Any]) -> None:
    """Le groupe, le numéro de vue et l'URL de la vue sont tous obligatoires."""
    for champ in ("groupe_id", "numero_vue", "url_vue"):
        champs = {k: v for k, v in acte_valide.items() if k != champ}
        with pytest.raises(ValidationError, match=champ):
            ActeArchive(**champs)


def test_acte_date_hors_annee(acte_valide: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="date_acte"):
        ActeArchive(**{**acte_valide, "date_acte": date(1866, 1, 2)})


def test_mention_valide() -> None:
    mention = MentionArchive(
        mention_id=MENTION_ID,
        acte_id=ACTE_ID,
        role=Role.EPOUX,
        nom_brut="Schmitt",
        prenoms_bruts="Joseph",
        age=27,
        profession="vigneron",
        confiance=0.82,
    )
    assert mention.nom_norm is None


@pytest.mark.parametrize("confiance", [-0.1, 1.1, None])
def test_mention_confiance_invalide(confiance: float | None) -> None:
    with pytest.raises(ValidationError):
        MentionArchive(mention_id=MENTION_ID, acte_id=ACTE_ID, role="epoux", confiance=confiance)


def test_personne_candidate_libelle_obligatoire() -> None:
    assert PersonneCandidate(personne_id=PERSONNE_ID, libelle="SCHMITT Joseph").libelle
    with pytest.raises(ValidationError):
        PersonneCandidate(personne_id=PERSONNE_ID, libelle=" ")


def test_lien_propose_par_defaut() -> None:
    lien = LienMentionPersonne(mention_id=MENTION_ID, personne_id=PERSONNE_ID, score=0.74)
    assert lien.statut is StatutLien.PROPOSE
    assert lien.decide_le is None


def test_lien_tranche_avec_date() -> None:
    decide_le = datetime(2026, 11, 17, 18, 0, tzinfo=UTC)
    lien = LienMentionPersonne(
        mention_id=MENTION_ID,
        personne_id=PERSONNE_ID,
        score=0.74,
        statut="valide",
        decide_le=decide_le,
    )
    assert lien.statut is StatutLien.VALIDE


@pytest.mark.parametrize(
    ("statut", "decide_le"),
    [
        ("valide", None),
        ("rejete", None),
        ("propose", datetime(2026, 11, 17, tzinfo=UTC)),
    ],
)
def test_lien_decision_incoherente(statut: str, decide_le: datetime | None) -> None:
    with pytest.raises(ValidationError, match="decide_le"):
        LienMentionPersonne(
            mention_id=MENTION_ID,
            personne_id=PERSONNE_ID,
            score=0.5,
            statut=statut,
            decide_le=decide_le,
        )


def test_lien_date_naive_rejetee() -> None:
    with pytest.raises(ValidationError, match="fuseau"):
        LienMentionPersonne(
            mention_id=MENTION_ID,
            personne_id=PERSONNE_ID,
            score=0.5,
            statut="rejete",
            decide_le=datetime(2026, 11, 17),
        )


def _valeurs_domaine(nom: str) -> set[str]:
    """Valeurs autorisées d'un domaine ``CREATE DOMAIN nom AS text CHECK (VALUE IN (…))``."""
    sql = SCHEMA_SQL.read_text(encoding="utf-8")
    definition = re.search(rf"CREATE DOMAIN {nom} AS text CHECK \(VALUE IN \((.*?)\)\);", sql, re.S)
    assert definition is not None, f"domaine {nom} introuvable dans schema.sql"
    return set(re.findall(r"'([^']+)'", definition.group(1)))


@pytest.mark.parametrize(
    ("domaine", "enumeration"),
    [
        ("type_acte", TypeActe),
        ("role_mention", Role),
        ("langue_acte", Langue),
        ("statut_lien", StatutLien),
    ],
)
def test_domaines_sql_concordent(domaine: str, enumeration: type) -> None:
    assert _valeurs_domaine(domaine) == {membre.value for membre in enumeration}
