"""Tests du schéma PostgreSQL : la base refuse tout acte sans lien vérifiable vers sa source.

Chaque test exécute ``schema.sql`` puis ses propres requêtes avec ``psql``, dans une
transaction annulée à la fin : rien n'est laissé dans la base. Les tests sont ignorés si
``psql`` est absent ou si la variable ``DOUDOUMIL_PG_TEST`` n'est pas définie. Elle contient
la chaîne de connexion d'une base de test, par exemple ``postgresql:///doudoumil_test``.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

import doudoumil_search

DSN = os.environ.get("DOUDOUMIL_PG_TEST")
SCHEMA_SQL = (Path(doudoumil_search.__file__).parent / "sql" / "schema.sql").read_text(
    encoding="utf-8"
)

pytestmark = pytest.mark.skipif(
    DSN is None or shutil.which("psql") is None,
    reason="PostgreSQL non configuré (psql et DOUDOUMIL_PG_TEST requis)",
)

GROUPE = "'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'"
ACTE = "'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'"
MENTION = "'cccccccccccccccccccccccccccccccc'"
PERSONNE = "'dddddddddddddddddddddddddddddddd'"
URL_REGISTRE = "https://archives68.alsace.eu/ark:/46858/5zjkf8h67dr9"

INSERER_GROUPE = f"""
INSERT INTO groupe_archives VALUES (
    {GROUPE}, 'Archives d''Alsace, site de Colmar', '68', NULL, 'Mittelwihr',
    ARRAY['mariage']::type_acte[], 1863, 1872, '5Mi320/7', 77, '{URL_REGISTRE}',
    'https://archives.alsace.eu/media/z21hqaxq/licence-etalab.pdf', '2026-11-17',
    'Archives d''Alsace, site de Colmar'
);
"""


def inserer_acte(
    *, groupe: str = GROUPE, vue: str = "12", url: str = f"'{URL_REGISTRE}/vue-12'"
) -> str:
    """Requête d'insertion d'un acte de mariage ; chaque argument est un littéral SQL."""
    return f"""
INSERT INTO acte VALUES (
    {ACTE}, {groupe}, {vue}, {url}, 0, 840, 1900, 1200, 'mariage', 1865, '1865-05-03',
    NULL, 'Mittelwihr', 'fr'
);
"""


INSERER_MENTION_PERSONNE = f"""
INSERT INTO mention (mention_id, acte_id, role, nom_brut, confiance)
    VALUES ({MENTION}, {ACTE}, 'epoux', 'Schmitt', 0.82);
INSERT INTO personne_candidate VALUES ({PERSONNE}, 'SCHMITT Joseph');
"""


def executer(sql: str) -> subprocess.CompletedProcess[str]:
    """Applique le schéma puis ``sql`` dans un schéma temporaire, et annule tout."""
    script = "\n".join(
        [
            "BEGIN;",
            "CREATE SCHEMA test_registre;",
            "SET LOCAL search_path TO test_registre;",
            SCHEMA_SQL,
            sql,
            "ROLLBACK;",
        ]
    )
    assert DSN is not None
    return subprocess.run(
        ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", DSN, "-f", "-"],
        input=script,
        capture_output=True,
        text=True,
        check=False,
    )


def verifier_refus(sql: str, message: str) -> None:
    """Vérifie que la base refuse ``sql`` avec une erreur contenant ``message``.

    Les messages de PostgreSQL peuvent être traduits selon la configuration du serveur : on
    cherche donc des noms de colonnes, de contraintes ou de domaines, jamais leur libellé.
    """
    resultat = executer(sql)
    assert resultat.returncode != 0, "la base aurait dû refuser la requête"
    assert message in resultat.stderr, resultat.stderr


def test_insertions_valides() -> None:
    sql = INSERER_GROUPE + inserer_acte() + INSERER_MENTION_PERSONNE
    sql += f"INSERT INTO lien_mention_personne VALUES ({MENTION}, {PERSONNE}, 0.74);"
    resultat = executer(sql)
    assert resultat.returncode == 0, resultat.stderr


def test_acte_sans_groupe_refuse() -> None:
    verifier_refus(INSERER_GROUPE + inserer_acte(groupe="NULL"), "groupe_id")


def test_acte_groupe_inconnu_refuse() -> None:
    inconnu = "'eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee'"
    verifier_refus(INSERER_GROUPE + inserer_acte(groupe=inconnu), "acte_groupe_id_fkey")


def test_acte_sans_vue_refuse() -> None:
    verifier_refus(INSERER_GROUPE + inserer_acte(vue="NULL"), "numero_vue")


def test_acte_sans_url_refuse() -> None:
    verifier_refus(INSERER_GROUPE + inserer_acte(url="NULL"), "url_vue")


def test_acte_url_non_https_refusee() -> None:
    url = "'http://archives68.alsace.eu/ark:/46858/5zjkf8h67dr9/vue-12'"
    verifier_refus(INSERER_GROUPE + inserer_acte(url=url), "url_https")


def test_acte_vue_hors_registre_refusee() -> None:
    verifier_refus(INSERER_GROUPE + inserer_acte(vue="78"), "hors du registre")


def test_acte_vue_sur_autre_site_refusee() -> None:
    url = "'https://archives.paris.fr/image/12150557'"
    verifier_refus(INSERER_GROUPE + inserer_acte(url=url), "site du registre")


def test_groupe_reduit_sous_ses_actes_refuse() -> None:
    sql = INSERER_GROUPE + inserer_acte()
    sql += f"UPDATE groupe_archives SET nombre_vues = 10 WHERE groupe_id = {GROUPE};"
    verifier_refus(sql, "sortirait du registre")


def test_groupe_change_de_site_refuse() -> None:
    sql = INSERER_GROUPE + inserer_acte()
    sql += (
        "UPDATE groupe_archives SET url_registre = 'https://archives.paris.fr/x' "
        f"WHERE groupe_id = {GROUPE};"
    )
    verifier_refus(sql, "sortirait du registre")


def test_groupe_types_vides_refuse() -> None:
    sql = INSERER_GROUPE.replace("ARRAY['mariage']::type_acte[]", "ARRAY[]::type_acte[]")
    verifier_refus(sql, "groupe_archives_types_actes_check")


def test_groupe_type_inconnu_refuse() -> None:
    sql = INSERER_GROUPE.replace("ARRAY['mariage']", "ARRAY['divorce']")
    verifier_refus(sql, "type_acte")


def test_lien_valide_sans_date_refuse() -> None:
    sql = INSERER_GROUPE + inserer_acte() + INSERER_MENTION_PERSONNE
    sql += f"INSERT INTO lien_mention_personne VALUES ({MENTION}, {PERSONNE}, 0.9, 'valide');"
    verifier_refus(sql, "lien_mention_personne_check")


def test_mention_validee_pour_deux_personnes_refusee() -> None:
    autre = "'ffffffffffffffffffffffffffffffff'"
    sql = INSERER_GROUPE + inserer_acte() + INSERER_MENTION_PERSONNE
    sql += f"INSERT INTO personne_candidate VALUES ({autre}, 'SCHMIDT Joseph');"
    for personne in (PERSONNE, autre):
        sql += (
            f"INSERT INTO lien_mention_personne "
            f"VALUES ({MENTION}, {personne}, 0.9, 'valide', now());"
        )
    verifier_refus(sql, "lien_valide_unique_idx")
