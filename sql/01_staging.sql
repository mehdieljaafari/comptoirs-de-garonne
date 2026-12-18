-- =============================================================================
-- 01_staging.sql : tables de passage, une par source
-- Alimentées par etl/chargement_dwh.py à partir des fichiers nettoyés et des
-- référentiels. Vidées et rechargées à chaque exécution.
-- =============================================================================

CREATE TABLE IF NOT EXISTS staging.ventes (
    num_ticket            text,
    num_ligne             integer,
    date_heure            timestamp,
    code_magasin          text,
    canal                 text,
    ean                   text,
    libelle_caisse        text,
    quantite              integer,
    prix_unitaire_ttc     numeric(10, 2),
    remise_ttc            numeric(10, 2),
    mode_paiement         text,
    article_non_reference boolean,
    heure_plafonnee       boolean
);

CREATE TABLE IF NOT EXISTS staging.stocks (
    date_inventaire date,
    code_magasin    text,
    ean             text,
    libelle         text,
    stock_fin_mois  integer
);

CREATE TABLE IF NOT EXISTS staging.produits (
    code_article   text,
    ean            text,
    libelle        text,
    categorie      text,
    sous_categorie text,
    marque         text,
    taux_tva       numeric(4, 2),
    prix_vente_ttc numeric(10, 2),
    prix_achat_ht  numeric(10, 2),
    date_creation  date,
    actif          boolean,
    date_arret     date
);

CREATE TABLE IF NOT EXISTS staging.magasins (
    code_magasin        text,
    nom_magasin         text,
    ville               text,
    departement         text,
    region_commerciale  text,
    surface_m2          integer,
    date_ouverture      date,
    ouvert_dimanche     boolean
);

CREATE TABLE IF NOT EXISTS staging.historique_regions (
    code_magasin       text,
    region_commerciale text,
    date_debut         date,
    date_fin           date
);

CREATE TABLE IF NOT EXISTS staging.objectifs (
    code_magasin   text,
    mois           date,
    objectif_ca_ht numeric(12, 2)
);
