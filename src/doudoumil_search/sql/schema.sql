-- Schéma PostgreSQL (version 16 ou plus) du registre des sources et des actes d'archives.
--
-- Règle centrale : aucun acte sans lien vérifiable vers sa source officielle. Elle est
-- imposée par la base et non par l'application :
--   - un acte référence obligatoirement son groupe d'archives (registre) et porte un numéro
--     de vue et une URL de vue en HTTPS ;
--   - le numéro de vue doit être compris dans le nombre de vues du registre ;
--   - la vue doit être hébergée sur le même site que la page du registre.
-- Les deux dernières règles portent sur deux tables : elles sont vérifiées par déclencheur,
-- à l'insertion ou la modification d'un acte comme à la modification d'un registre.
--
-- Les valeurs autorisées des domaines reprennent les énumérations de
-- doudoumil_search.pivot et doudoumil_search.registre ; un test vérifie leur concordance.
-- Le script ne fixe pas de schéma : il crée les objets dans le premier schéma du search_path.

CREATE DOMAIN identifiant AS text CHECK (VALUE ~ '^[0-9a-f]{32}$');
CREATE DOMAIN url_https AS text CHECK (VALUE ~ '^https://[^\s/]+(/\S*)?$');
CREATE DOMAIN texte_non_vide AS text CHECK (VALUE ~ '^\s*\S');
CREATE DOMAIN code_insee AS text CHECK (VALUE ~ '^\d[\dAB]\d{3}$');
CREATE DOMAIN departement AS text CHECK (VALUE ~ '^(\d{2}|2[AB]|97[1-6])$');
CREATE DOMAIN confiance AS real CHECK (VALUE BETWEEN 0 AND 1);

CREATE DOMAIN type_acte AS text CHECK (VALUE IN (
    'naissance', 'mariage', 'deces', 'bapteme', 'sepulture', 'recensement', 'autre'
));
CREATE DOMAIN role_mention AS text CHECK (VALUE IN (
    'sujet', 'pere', 'mere', 'epoux', 'epouse', 'enfant', 'temoin', 'chef_menage', 'autre'
));
CREATE DOMAIN langue_acte AS text CHECK (VALUE IN ('fr', 'de', 'la'));
CREATE DOMAIN statut_lien AS text CHECK (VALUE IN ('propose', 'valide', 'rejete'));

-- Hôte d'une URL HTTPS, en minuscules : « https://Archives67.alsace.eu/ark:/… » donne
-- « archives67.alsace.eu ».
CREATE FUNCTION hote_url(url text) RETURNS text
    LANGUAGE sql IMMUTABLE STRICT
    RETURN lower(substring(url FROM '^https://([^/]+)'));

CREATE TABLE groupe_archives (
    groupe_id            identifiant PRIMARY KEY,
    depot                texte_non_vide NOT NULL,
    departement          departement NOT NULL,
    commune_code_insee   code_insee,
    commune_label        texte_non_vide NOT NULL,
    types_actes          type_acte[] NOT NULL CHECK (cardinality(types_actes) > 0),
    annee_debut          smallint NOT NULL CHECK (annee_debut BETWEEN 1500 AND 2100),
    annee_fin            smallint NOT NULL CHECK (annee_fin BETWEEN 1500 AND 2100),
    cote                 texte_non_vide NOT NULL,
    nombre_vues          integer NOT NULL CHECK (nombre_vues > 0),
    url_registre         url_https NOT NULL,
    url_licence          url_https NOT NULL,
    licence_consultee_le date NOT NULL,
    mention_paternite    texte_non_vide NOT NULL,
    CHECK (annee_debut <= annee_fin),
    UNIQUE (depot, cote)
);

CREATE TABLE acte (
    acte_id         identifiant PRIMARY KEY,
    groupe_id       identifiant NOT NULL REFERENCES groupe_archives,
    numero_vue      integer NOT NULL CHECK (numero_vue > 0),
    url_vue         url_https NOT NULL,
    zone_x          integer NOT NULL CHECK (zone_x >= 0),
    zone_y          integer NOT NULL CHECK (zone_y >= 0),
    zone_largeur    integer NOT NULL CHECK (zone_largeur > 0),
    zone_hauteur    integer NOT NULL CHECK (zone_hauteur > 0),
    type            type_acte NOT NULL,
    annee           smallint NOT NULL CHECK (annee BETWEEN 1500 AND 2100),
    date_acte       date CHECK (extract(year FROM date_acte) = annee),
    lieu_code_insee code_insee,
    lieu_label      text,
    langue          langue_acte NOT NULL
);
CREATE INDEX acte_groupe_idx ON acte (groupe_id);

CREATE TABLE mention (
    mention_id    identifiant PRIMARY KEY,
    acte_id       identifiant NOT NULL REFERENCES acte,
    role          role_mention NOT NULL,
    nom_brut      text,
    nom_norm      text,
    prenoms_bruts text,
    prenoms_norm  text,
    age           smallint CHECK (age BETWEEN 0 AND 130),
    profession    text,
    confiance     confiance NOT NULL
);
CREATE INDEX mention_acte_idx ON mention (acte_id);

CREATE TABLE personne_candidate (
    personne_id identifiant PRIMARY KEY,
    libelle     texte_non_vide NOT NULL
);

CREATE TABLE lien_mention_personne (
    mention_id  identifiant NOT NULL REFERENCES mention,
    personne_id identifiant NOT NULL REFERENCES personne_candidate,
    score       confiance NOT NULL,
    statut      statut_lien NOT NULL DEFAULT 'propose',
    decide_le   timestamptz,
    PRIMARY KEY (mention_id, personne_id),
    -- La date de décision est renseignée si et seulement si le lien a été tranché.
    CHECK ((statut = 'propose') = (decide_le IS NULL))
);
CREATE INDEX lien_personne_idx ON lien_mention_personne (personne_id);
-- Une mention ne peut être validée que pour une seule personne.
CREATE UNIQUE INDEX lien_valide_unique_idx ON lien_mention_personne (mention_id)
    WHERE statut = 'valide';

-- Vérifie qu'un acte pointe vers une vue existante du registre, sur le site du registre.
-- Si le groupe n'existe pas, la requête ne trouve rien et la clé étrangère rejette l'acte.
CREATE FUNCTION verifier_source_acte() RETURNS trigger
    LANGUAGE plpgsql AS $$
DECLARE
    registre groupe_archives%ROWTYPE;
BEGIN
    SELECT * INTO registre FROM groupe_archives WHERE groupe_id = NEW.groupe_id;
    IF NEW.numero_vue > registre.nombre_vues THEN
        RAISE EXCEPTION 'vue % hors du registre % (% vues)',
            NEW.numero_vue, registre.cote, registre.nombre_vues;
    END IF;
    IF hote_url(NEW.url_vue) <> hote_url(registre.url_registre) THEN
        RAISE EXCEPTION 'vue hébergée sur % et non sur le site du registre % (%)',
            hote_url(NEW.url_vue), registre.cote, hote_url(registre.url_registre);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER acte_source_trg
    BEFORE INSERT OR UPDATE OF groupe_id, numero_vue, url_vue ON acte
    FOR EACH ROW EXECUTE FUNCTION verifier_source_acte();

-- Empêche de modifier un registre d'une façon qui rendrait invalides les liens de ses actes.
CREATE FUNCTION verifier_actes_du_groupe() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM acte
        WHERE groupe_id = NEW.groupe_id
          AND (numero_vue > NEW.nombre_vues
               OR hote_url(url_vue) <> hote_url(NEW.url_registre))
    ) THEN
        RAISE EXCEPTION 'le registre % a des actes dont la vue sortirait du registre',
            NEW.cote;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER groupe_actes_trg
    BEFORE UPDATE OF nombre_vues, url_registre ON groupe_archives
    FOR EACH ROW EXECUTE FUNCTION verifier_actes_du_groupe();
