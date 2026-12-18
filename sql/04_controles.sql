-- =============================================================================
-- 04_controles.sql : contrôles après chargement
-- Renvoie une ligne par contrôle (controle, attendu, obtenu). Un écart fait
-- échouer etl/chargement_dwh.py, qui annule alors tout le chargement.
-- =============================================================================

SELECT 'Lignes de vente' AS controle,
       (SELECT count(*) FROM staging.ventes)::numeric AS attendu,
       (SELECT count(*) FROM dwh.fait_ventes)::numeric AS obtenu
UNION ALL
SELECT 'Lignes de stock',
       (SELECT count(*) FROM staging.stocks), (SELECT count(*) FROM dwh.fait_stocks)
UNION ALL
SELECT 'Lignes d''objectif',
       (SELECT count(*) FROM staging.objectifs), (SELECT count(*) FROM dwh.fait_objectifs)
UNION ALL
SELECT 'Produits (article divers compris)',
       (SELECT count(*) + 1 FROM staging.produits), (SELECT count(*) FROM dwh.dim_produit)
UNION ALL
SELECT 'Versions de magasin',
       (SELECT count(*) FROM staging.historique_regions), (SELECT count(*) FROM dwh.dim_magasin)
UNION ALL
SELECT 'Magasins avec exactement une version actuelle',
       (SELECT count(*) FROM staging.magasins),
       (SELECT count(*) FROM (SELECT code_magasin FROM dwh.dim_magasin
                              GROUP BY code_magasin
                              HAVING count(*) FILTER (WHERE est_version_actuelle) = 1) t)
UNION ALL
SELECT 'Versions de magasin qui se chevauchent ou laissent un trou', 0,
       (SELECT count(*) FROM (SELECT date_debut,
                                     lag(date_fin) OVER (PARTITION BY code_magasin ORDER BY date_debut) AS fin_precedente
                              FROM dwh.dim_magasin) t
        WHERE date_debut <> fin_precedente + 1)
UNION ALL
SELECT 'Région actuelle différente de la dernière version', 0,
       (SELECT count(*) FROM dwh.dim_magasin
        WHERE est_version_actuelle AND region_historique <> region_actuelle)
UNION ALL
SELECT 'Ventes de référence sans marge', 0,
       (SELECT count(*) FROM dwh.fait_ventes WHERE produit_key <> 0 AND marge_brute IS NULL)
UNION ALL
SELECT 'Tickets mêlant ventes et retours', 0,
       (SELECT count(*) FROM (SELECT num_ticket FROM dwh.fait_ventes
                              GROUP BY num_ticket
                              HAVING bool_or(est_retour) AND NOT bool_and(est_retour)) t);
