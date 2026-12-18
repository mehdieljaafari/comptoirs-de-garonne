-- =============================================================================
-- 03_chargement_dwh.sql : staging -> modèle en étoile
-- Rechargement complet, exécuté par etl/chargement_dwh.py dans une transaction :
-- en cas d'erreur, l'ancien contenu du datamart est conservé.
-- =============================================================================

TRUNCATE dwh.fait_ventes, dwh.fait_stocks, dwh.fait_objectifs,
         dwh.dim_date, dwh.dim_produit, dwh.dim_magasin;

-- dim_date : années complètes couvrant les ventes, les stocks et les objectifs -----
INSERT INTO dwh.dim_date
WITH bornes AS (
    SELECT date_trunc('year', min(d))::date AS debut,
           (date_trunc('year', max(d)) + interval '1 year - 1 day')::date AS fin
    FROM (
        SELECT min(date_heure)::date AS d FROM staging.ventes
        UNION ALL SELECT max(date_heure)::date FROM staging.ventes
        UNION ALL SELECT max(date_inventaire) FROM staging.stocks
        UNION ALL SELECT max(mois) FROM staging.objectifs
    ) t
),
jours AS (
    SELECT generate_series(debut, fin, interval '1 day')::date AS j FROM bornes
),
libelles AS (
    SELECT j,
           (ARRAY['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
                  'août', 'septembre', 'octobre', 'novembre', 'décembre']
           )[extract(month FROM j)::int] AS nom_mois,
           (ARRAY['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
           )[extract(isodow FROM j)::int] AS nom_jour
    FROM jours
)
SELECT to_char(j, 'YYYYMMDD')::int,
       j,
       extract(year FROM j),
       extract(quarter FROM j),
       extract(month FROM j),
       nom_mois,
       to_char(j, 'YYYYMM')::int,
       nom_mois || ' ' || extract(year FROM j),
       extract(isodow FROM j),
       nom_jour,
       j = (date_trunc('month', j) + interval '1 month - 1 day')::date,
       -- Dates relevées dans les taux de remise de 2025 et 2026 (voir le notebook, partie 3)
       CASE
           WHEN extract(year FROM j) NOT IN (2025, 2026) THEN 'Aucune'
           WHEN to_char(j, 'MMDD') BETWEEN '0108' AND '0203' THEN 'Soldes de janvier'
           WHEN to_char(j, 'MMDD') BETWEEN '0915' AND '0928' THEN 'Foire aux vins'
           ELSE 'Aucune'
       END
FROM libelles;

-- dim_produit ----------------------------------------------------------------------
-- Clé 0 : article saisi à la main en caisse. TVA de 20 % par convention, pas de coût.
INSERT INTO dwh.dim_produit
VALUES (0, 'DIVERS', '0000000000000', 'Article divers', 'Articles divers', 'Articles divers',
        'Non renseignée', 20, NULL, NULL, NULL, NULL, true, true);

INSERT INTO dwh.dim_produit
SELECT row_number() OVER (ORDER BY code_article),
       code_article, ean, libelle, categorie, sous_categorie, marque, taux_tva,
       prix_vente_ttc, prix_achat_ht, date_creation, date_arret, actif, false
FROM staging.produits;

-- dim_magasin : une version par période de rattachement à une région -----------------
INSERT INTO dwh.dim_magasin
SELECT row_number() OVER (ORDER BY h.code_magasin, h.date_debut),
       h.code_magasin, m.nom_magasin, m.ville, m.departement, m.surface_m2,
       m.date_ouverture, m.ouvert_dimanche,
       h.region_commerciale,
       m.region_commerciale,
       h.date_debut,
       coalesce(h.date_fin, DATE '9999-12-31'),
       h.date_fin IS NULL
FROM staging.historique_regions h
JOIN staging.magasins m USING (code_magasin);

-- fait_ventes ------------------------------------------------------------------------
-- Jointures externes volontaires : une clé introuvable viole NOT NULL et arrête le
-- chargement, au lieu de faire disparaître des ventes.
INSERT INTO dwh.fait_ventes
SELECT v.num_ticket,
       v.num_ligne,
       to_char(v.date_heure, 'YYYYMMDD')::int,
       p.produit_key,
       m.magasin_key,
       v.date_heure::time,
       v.heure_plafonnee,
       v.canal,
       v.mode_paiement,
       v.quantite < 0,
       -- Hors magasins ouverts depuis 2025, et hors février pour Bordeaux Chartrons
       -- (fermé pour travaux du 2 au 22/02/2026), les deux années.
       m.date_ouverture < DATE '2025-01-01'
           AND NOT (v.code_magasin = 'BX01' AND extract(month FROM v.date_heure) = 2),
       v.quantite,
       v.prix_unitaire_ttc,
       v.remise_ttc,
       c.ca_ht,
       v.remise_ttc / (1 + p.taux_tva / 100),
       p.prix_achat_ht * v.quantite,
       c.ca_ht - p.prix_achat_ht * v.quantite
FROM staging.ventes v
LEFT JOIN dwh.dim_produit p ON p.ean = v.ean
LEFT JOIN dwh.dim_magasin m ON m.code_magasin = v.code_magasin
                           AND v.date_heure::date BETWEEN m.date_debut AND m.date_fin
CROSS JOIN LATERAL (
    SELECT (v.prix_unitaire_ttc * v.quantite - v.remise_ttc) / (1 + p.taux_tva / 100) AS ca_ht
) c;

-- fait_stocks ------------------------------------------------------------------------
INSERT INTO dwh.fait_stocks
SELECT to_char(s.date_inventaire, 'YYYYMMDD')::int,
       p.produit_key,
       m.magasin_key,
       s.stock_fin_mois,
       s.stock_fin_mois * p.prix_achat_ht,
       coalesce(p.date_arret < s.date_inventaire, false),
       s.stock_fin_mois = 0 AND NOT coalesce(p.date_arret < s.date_inventaire, false)
FROM staging.stocks s
LEFT JOIN dwh.dim_produit p ON p.ean = s.ean
LEFT JOIN dwh.dim_magasin m ON m.code_magasin = s.code_magasin
                           AND s.date_inventaire BETWEEN m.date_debut AND m.date_fin;

-- fait_objectifs ---------------------------------------------------------------------
INSERT INTO dwh.fait_objectifs
SELECT to_char(o.mois, 'YYYYMMDD')::int, m.magasin_key, o.objectif_ca_ht
FROM staging.objectifs o
LEFT JOIN dwh.dim_magasin m ON m.code_magasin = o.code_magasin
                           AND o.mois BETWEEN m.date_debut AND m.date_fin;
