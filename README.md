# doudoumil-search

Moteur de recherche généalogique personnel, fonctionnant entièrement en local. Il indexe des
notices nominatives issues d'archives françaises et les interroge avec tolérance aux variantes
orthographiques. Il les rapproche ensuite des individus d'un arbre GEDCOM.

La recherche approchée est le cas nominal : les sources transcrites automatiquement (par
exemple les recensements Socface) ont un taux d'erreur de 15 à 20 %. Chaque résultat porte un
niveau de confiance, et chaque notice garde sa provenance (cote, vue, URL).

## Prérequis

- [uv](https://docs.astral.sh/uv/) ≥ 0.4
- Python 3.11 (uv l'installe si besoin : `uv python install 3.11`)

## Installation

```bash
uv sync
```

Pour installer le projet sur un autre ordinateur (Git, PostgreSQL, base de test), voir
[docs/installation-autre-pc.md](docs/installation-autre-pc.md).

## Vérifications

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

## Modèle pivot

Toutes les sources sont ramenées à deux tables, définies dans
`src/doudoumil_search/pivot.py` (validation Pydantic) et `src/doudoumil_search/schemas.py`
(schémas Parquet) :

- `actes` : le document d'archive et sa provenance (`source`, `depot`, `cote`, `vue`,
  `url_image`) ;
- `mentions` : les personnes citées dans l'acte avec leur rôle (sujet, père, mère, témoin…).

Les identifiants `acte_id` et `mention_id` sont des empreintes déterministes de la source et
de la ligne d'origine. Réingérer un fichier redonne donc les mêmes identifiants.

## Registre des sources (archives en ligne)

Les actes transcrits depuis les archives en ligne (Paris, Alsace) sont stockés dans une base
PostgreSQL locale, décrite par `src/doudoumil_search/sql/schema.sql`. Les modèles de validation
correspondants sont dans `src/doudoumil_search/registre.py`.

| table | contenu |
|---|---|
| `groupe_archives` | un registre : dépôt, cote, période, nombre de vues, URL officielle, licence consultée |
| `acte` | un acte repéré sur une vue : numéro et URL de la vue, zone, type, date, lieu, langue |
| `mention` | une personne citée dans l'acte, avec un score de confiance |
| `personne_candidate` | un regroupement de mentions qui désignent probablement la même personne |
| `lien_mention_personne` | le rattachement d'une mention à une personne : score et statut (proposé, validé, rejeté) |

La base refuse tout acte sans lien vérifiable vers sa source. Un acte doit référencer son
registre et porter un numéro de vue compris dans le registre, ainsi qu'une URL de vue en HTTPS
hébergée sur le site du registre.

Pour exécuter les tests du schéma, il faut PostgreSQL 16 ou plus, avec le client `psql`, et
une base de test vide :

```bash
sudo apt install postgresql            # Ubuntu 24.04 fournit PostgreSQL 16
sudo service postgresql start          # sous WSL, le service ne démarre pas tout seul
sudo -u postgres createuser --createdb "$USER"
createdb doudoumil_test
export DOUDOUMIL_PG_TEST=postgresql:///doudoumil_test
uv run pytest tests/test_schema_sql.py
```

Sans `DOUDOUMIL_PG_TEST`, ces tests sont ignorés.

## Collecte des vues (jalon 2)

La collecte lit le manifeste IIIF d'un registre, puis télécharge ses vues. Elle fonctionne avec
le site des Archives d'Alsace à Strasbourg (`archives67.alsace.eu`).

Décrire un registre, sans télécharger d'image :

```bash
uv run python -m doudoumil_search.collecte registre https://archives67.alsace.eu/ark:/78665/2023531/manifest
```

Télécharger des vues demande un **accord écrit du service d'archives**, à enregistrer dans
`data/accords.toml`. Sans accord en vigueur, la commande s'arrête avant toute requête.

```toml
["archives67.alsace.eu"]
recu_le = 2027-01-15
reference = "Courriel des Archives d'Alsace du 15/01/2027"
contact = "adresse@exemple.fr"   # transmise au site avec chaque requête
vues_max = 10000                 # total autorisé sur ce site
intervalle_s = 5
expire_le = 2027-12-31           # facultatif
```

```bash
uv run python -m doudoumil_search.collecte vues --vues 1-9 https://archives67.alsace.eu/ark:/78665/2023531/manifest
```

- Au moins 5 secondes séparent deux requêtes, plus si robots.txt ou l'accord le demande. Ne
  lancer qu'une collecte à la fois.
- Un refus du site (code 403, 429, 503, redirection, page anti-robot) arrête la collecte.
- Une collecte interrompue reprend où elle en était. Le journal `journal.jsonl` garde le lien
  permanent de chaque vue : l'image peut être supprimée après transcription.
- La collecte s'arrête quand 10 Go d'images sont présents sur le disque.

## Couches de données

Tout est écrit sous `data/`, qui n'est pas versionné :

| couche | contenu |
|---|---|
| `data/bronze/` | fichiers sources tels que téléchargés, et leur conversion au format pivot sans normalisation |
| `data/silver/` | Parquet pivot avec les champs normalisés (`nom_norm`, `nom_phonetique`…) |
| `data/gold/` | base DuckDB indexée pour la recherche |

Une couche ne modifie jamais la précédente : chaque étape produit de nouveaux fichiers.

## Démonstration (jalon 1)

```bash
uv run python -c "from doudoumil_search.schemas import SCHEMA_ACTES, SCHEMA_MENTIONS; print(SCHEMA_ACTES); print(SCHEMA_MENTIONS)"
```

## Arborescence

```
src/doudoumil_search/
├── pivot.py        # modèle pivot (Acte, Mention) et fabriquer_id()
├── schemas.py      # schémas Parquet
├── registre.py     # registre des sources : groupes d'archives, actes, mentions, personnes
├── sql/schema.sql  # schéma PostgreSQL et contraintes de traçabilité
├── collecte/       # vues des registres en ligne : manifeste IIIF, accords, téléchargement
├── ingest/         # connecteurs INSEE décès, Socface
├── normalize/      # normalisation des noms et des lieux
├── search/         # moteur de recherche DuckDB
├── api/            # API FastAPI
└── linkage/        # rapprochement avec l'arbre GEDCOM
tests/
notebooks/          # exploration de la qualité des sources
```
