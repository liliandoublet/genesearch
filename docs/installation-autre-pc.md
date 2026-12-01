# Installer le projet sur un autre ordinateur

Ce guide remet le projet en état de marche sur un second PC : dépôt, environnement Python,
PostgreSQL, tests. Il a été écrit et vérifié sur Ubuntu 24.04 sous WSL2 ; les autres systèmes
sont indiqués quand la démarche diffère, mais n'ont pas été testés.

Tout reste en local : aucune donnée n'est envoyée à un service tiers, et le dépôt ne contient
que du code et de la documentation. Les données (couches bronze, silver et gold) sont dans
`data/`, qui n'est pas versionné.

## Ce dont tu as besoin

| Outil | Version | Rôle |
|---|---|---|
| Git | récente | récupérer le dépôt |
| uv | 0.4 ou plus | installe Python 3.11 et les dépendances |
| PostgreSQL | 16 ou plus, avec le client `psql` | base du registre des sources |

Python 3.11 n'est pas à installer à la main : `uv` s'en charge. Le projet exige exactement la
série 3.11 (`requires-python = ">=3.11,<3.12"`).

La transcription locale (jalon 3) aura besoin d'un GPU, mais ce n'est pas encore le cas : rien
dans le dépôt ne l'utilise aujourd'hui.

## 1. Préparer le système

### Windows

Utilise WSL2 avec Ubuntu 24.04, comme sur le premier PC, puis suis les étapes Linux ci-dessous
**dans le terminal Ubuntu**. Dans une fenêtre PowerShell ouverte en administrateur :

```powershell
wsl --install -d Ubuntu-24.04
```

Redémarre si Windows le demande, puis ouvre « Ubuntu » dans le menu Démarrer.

### Linux (Ubuntu ou Debian)

```bash
sudo apt update
sudo apt install git postgresql
```

Sous Ubuntu 24.04, ce paquet installe PostgreSQL 16, la version minimale requise.

### macOS

Installe Git et PostgreSQL 16 ou plus avec le gestionnaire de paquets de ton choix, puis suis
les étapes suivantes. Les commandes `sudo service` et `sudo -u postgres` de l'étape 4 sont
propres à Ubuntu et seront à adapter.

## 2. Installer uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Ferme puis rouvre le terminal, et vérifie :

```bash
uv --version
```

La documentation d'uv est sur https://docs.astral.sh/uv/ (pour Windows hors WSL, elle donne la
commande PowerShell équivalente).

## 3. Récupérer le dépôt

Le dépôt distant est `https://github.com/liliandoublet/genesearch.git`. Vérifie sur le premier PC
que tes derniers commits y sont bien envoyés (`git status` doit indiquer que la branche est à
jour avec `origin/main`), sinon l'autre PC ne verra pas le travail récent.

```bash
git clone https://github.com/liliandoublet/genesearch.git
cd genesearch
```

Si le dépôt est privé, GitHub te demandera de t'authentifier au moment du `git clone`.

Sans passer par GitHub, depuis le premier PC :

```bash
git bundle create genesearch.bundle --all
```

Copie `genesearch.bundle` sur l'autre PC (clé USB, par exemple), puis :

```bash
git clone genesearch.bundle genesearch
cd genesearch
```

## 4. Installer l'environnement Python

```bash
uv sync
```

Cette commande installe Python 3.11 si besoin, crée `.venv/` et installe les dépendances
verrouillées dans `uv.lock` (polars, pydantic, ruff, pytest).

Vérifie que tout est vert :

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

Résultat attendu sans PostgreSQL configuré : `88 passed, 14 skipped`. Les 14 tests ignorés sont
ceux du schéma SQL ; l'étape suivante les active.

## 5. Configurer PostgreSQL

Démarre le service. Sous WSL, il ne se lance pas tout seul à l'ouverture du terminal :

```bash
sudo service postgresql start
```

Crée ton rôle de base de données, puis une base de test vide :

```bash
sudo -u postgres createuser --createdb "$USER"
createdb doudoumil_test
```

Indique aux tests où se trouve cette base :

```bash
export DOUDOUMIL_PG_TEST=postgresql:///doudoumil_test
uv run pytest
```

Résultat attendu : `102 passed`. Chaque test du schéma travaille dans un schéma temporaire annulé
à la fin : la base de test reste vide.

Pour ne pas retaper l'`export` à chaque session, ajoute la ligne à `~/.bashrc`, ou à `~/.zshrc`
si tu utilises zsh.

## 6. Ce qui n'est pas dans le dépôt

| Élément | Où le retrouver |
|---|---|
| `data/` (bronze, silver, gold) | non versionné ; à copier à part depuis le premier PC si besoin. Il n'existe pas encore : il sera créé par le pipeline (jalons 2 à 5). |
| `.venv/` et caches | recréés par `uv sync` |
| Base PostgreSQL de production | pas encore créée : elle le sera avec le pipeline. Quand elle existera, sauvegarde-la avec `pg_dump` et restaure-la avec `pg_restore` ou `psql`. |
| Secrets (mots de passe, clés) | aucun aujourd'hui. Ils resteront hors du dépôt. |

La documentation de référence est dans `docs/` :

- `jalon-0-evaluation.md` : évaluation des sources, de la transcription et de la stack ;
- `cadre-juridique-par-departement.docx` : cadre juridique national et fiches par département.

## 7. Dépannage

**`psql: error: connection ... No such file or directory`.** Le service n'est pas démarré :
`sudo service postgresql start`.

**`role "ton_nom" does not exist`.** Le rôle manque : `sudo -u postgres createuser --createdb "$USER"`.

**`database "doudoumil_test" does not exist`.** Crée-la : `createdb doudoumil_test`.

**Les 14 tests SQL restent ignorés.** La variable n'est pas définie dans ce terminal. Vérifie avec
`echo $DOUDOUMIL_PG_TEST`, et vérifie que `psql` est dans le chemin avec `which psql`.

**`uv: command not found` après l'installation.** Ferme et rouvre le terminal, ou exécute
`source ~/.bashrc`.

**Une autre version de Python est utilisée.** Le fichier `.python-version` fixe 3.11 : lance
`uv python install 3.11` puis `uv sync`.

## 8. Rester à jour entre les deux PC

Sur le PC qui a travaillé : `git push`. Sur l'autre :

```bash
git pull
uv sync
uv run pytest
```

`uv sync` n'est nécessaire que si `pyproject.toml` ou `uv.lock` ont changé.

## 9. Contrôle final

- [ ] `uv --version` répond ;
- [ ] `uv run ruff check` et `uv run ruff format --check` sont verts ;
- [ ] `uv run pytest` donne `102 passed` avec `DOUDOUMIL_PG_TEST` défini ;
- [ ] `psql -d doudoumil_test -c "select 1"` répond ;
- [ ] `git log --oneline` affiche les mêmes commits que sur le premier PC.
