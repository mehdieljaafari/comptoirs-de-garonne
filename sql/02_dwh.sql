-- =============================================================================
-- 02_dwh.sql : modèle en étoile (3 dimensions, 3 tables de faits)
-- Documentation : docs/modele_en_etoile.md
-- =============================================================================

-- Dimensions -------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dwh.dim_date (
    date_key              integer PRIMARY KEY,          -- AAAAMMJJ
    date_jour             date     NOT NULL UNIQUE,
    annee                 smallint NOT NULL,
    trimestre             smallint NOT NULL,
    mois                  smallint NOT NULL,
    nom_mois              text     NOT NULL,
    annee_mois            integer  NOT NULL,            -- AAAAMM, pour trier
    libelle_mois          text     NOT NULL,            -- « janvier 2026 »
    jour_semaine          smallint NOT NULL,            -- 1 = lundi, 7 = dimanche
    nom_jour              text     NOT NULL,
    est_fin_mois          boolean  NOT NULL,
    operation_commerciale text     NOT NULL             -- « Aucune » hors opération
);

CREATE TABLE IF NOT EXISTS dwh.dim_produit (
    produit_key         integer PRIMARY KEY,            -- 0 = article divers
    code_article        text    NOT NULL UNIQUE,
    ean                 char(13) NOT NULL UNIQUE,
    libelle             text    NOT NULL,
    categorie           text    NOT NULL,
    sous_categorie      text    NOT NULL,
    marque              text    NOT NULL,
    taux_tva            numeric(4, 2) NOT NULL,
    prix_vente_ttc      numeric(10, 2),
    prix_achat_ht       numeric(10, 2),                 -- coût actuel, inconnu pour l'article divers
    date_creation       date,
    date_arret          date,
    actif               boolean NOT NULL,
    est_article_divers  boolean NOT NULL
);

-- SCD de type 2 sur la région : une ligne par magasin et par période de rattachement.
CREATE TABLE IF NOT EXISTS dwh.dim_magasin (
    magasin_key      integer PRIMARY KEY,
    code_magasin     text    NOT NULL,
    nom_magasin      text    NOT NULL,
    ville            text    NOT NULL,
    departement      text    NOT NULL,
    surface_m2       integer NOT NULL,
    date_ouverture   date    NOT NULL,
    ouvert_dimanche  boolean NOT NULL,
    region_historique text   NOT NULL,                  -- région en vigueur au moment de la vente
    region_actuelle  text    NOT NULL,                  -- région d'aujourd'hui, sur toutes les versions
    date_debut       date    NOT NULL,
    date_fin         date    NOT NULL,                  -- 9999-12-31 = version en cours
    est_version_actuelle boolean NOT NULL,
    UNIQUE (code_magasin, date_debut),
    CHECK (date_debut <= date_fin)
);

-- Faits ------------------------------------------------------------------------

-- Grain : une ligne de ticket de caisse.
CREATE TABLE IF NOT EXISTS dwh.fait_ventes (
    num_ticket         text     NOT NULL,
    num_ligne          smallint NOT NULL,
    date_key           integer  NOT NULL REFERENCES dwh.dim_date,
    produit_key        integer  NOT NULL REFERENCES dwh.dim_produit,
    magasin_key        integer  NOT NULL REFERENCES dwh.dim_magasin,
    heure              time     NOT NULL,
    heure_plafonnee    boolean  NOT NULL,               -- 19:25 : heure réelle inconnue
    canal              text     NOT NULL,
    mode_paiement      text     NOT NULL,
    est_retour         boolean  NOT NULL,
    perimetre_constant boolean  NOT NULL,               -- à filtrer pour les évolutions N / N-1
    quantite           integer  NOT NULL,               -- négative pour un retour
    prix_unitaire_ttc  numeric(10, 2) NOT NULL,         -- avant remise
    remise_ttc         numeric(10, 2) NOT NULL,
    ca_ht              numeric(16, 6) NOT NULL,
    remise_ht          numeric(16, 6) NOT NULL,
    cout_achat_ht      numeric(16, 6),                  -- vide pour les articles divers
    marge_brute        numeric(16, 6),                  -- vide pour les articles divers
    PRIMARY KEY (num_ticket, num_ligne)
);
CREATE INDEX IF NOT EXISTS ix_fait_ventes_date    ON dwh.fait_ventes (date_key);
CREATE INDEX IF NOT EXISTS ix_fait_ventes_produit ON dwh.fait_ventes (produit_key);
CREATE INDEX IF NOT EXISTS ix_fait_ventes_magasin ON dwh.fait_ventes (magasin_key);

-- Grain : un article, dans un magasin, au dernier jour du mois.
-- Photo de stock : ne jamais additionner stock_fin_mois ou valeur_stock_ht sur plusieurs mois.
CREATE TABLE IF NOT EXISTS dwh.fait_stocks (
    date_key        integer NOT NULL REFERENCES dwh.dim_date,
    produit_key     integer NOT NULL REFERENCES dwh.dim_produit,
    magasin_key     integer NOT NULL REFERENCES dwh.dim_magasin,
    stock_fin_mois  integer NOT NULL CHECK (stock_fin_mois >= 0),
    valeur_stock_ht numeric(14, 2) NOT NULL,            -- au coût d'achat actuel
    article_arrete  boolean NOT NULL,                   -- arrêté avant l'inventaire
    est_rupture     boolean NOT NULL,                   -- stock à zéro d'un article non arrêté
    PRIMARY KEY (date_key, magasin_key, produit_key)
);
CREATE INDEX IF NOT EXISTS ix_fait_stocks_produit ON dwh.fait_stocks (produit_key);
CREATE INDEX IF NOT EXISTS ix_fait_stocks_magasin ON dwh.fait_stocks (magasin_key);

-- Grain : un magasin et un mois, rattaché au premier jour du mois.
CREATE TABLE IF NOT EXISTS dwh.fait_objectifs (
    date_key       integer NOT NULL REFERENCES dwh.dim_date,
    magasin_key    integer NOT NULL REFERENCES dwh.dim_magasin,
    objectif_ca_ht numeric(12, 2) NOT NULL,
    PRIMARY KEY (date_key, magasin_key)
);
