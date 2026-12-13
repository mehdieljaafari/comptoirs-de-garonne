-- =============================================================================
-- 00_init.sql : initialisation de l'environnement PostgreSQL (rejouable)
-- Projet : Comptoirs de Garonne - datamart des ventes
--
-- Crée (si absents) :
--   - le rôle applicatif cdg_etl (utilisé par l'ETL et Power BI)
--   - la base comptoirs_dwh, en UTF8
--   - les schémas staging (données brutes) et dwh (modèle en étoile)
--
-- Usage (PowerShell), en superutilisateur :
--   $env:CDG_ETL_PASSWORD = "ton_mot_de_passe"
--   chcp 65001
--   psql -U postgres -d postgres -f sql/00_init.sql
--
-- Idempotent : peut être relancé sans erreur. Le mot de passe n'est jamais
-- écrit dans le script, il est lu dans la variable d'environnement.
-- Nécessite psql 15+ (commande \getenv).
-- =============================================================================

\set ON_ERROR_STOP on

-- 1. Mot de passe lu depuis l'environnement --------------------------------
\getenv etl_password CDG_ETL_PASSWORD
\if :{?etl_password}
\else
    \echo 'ERREUR : définis la variable CDG_ETL_PASSWORD avant de lancer le script.'
    \quit
\endif

-- 2. Rôle applicatif (CREATE ROLE n'a pas de IF NOT EXISTS) ----------------
--    La requête ne renvoie une commande que si le rôle n'existe pas ;
--    \gexec exécute alors chaque ligne renvoyée comme une instruction SQL.
SELECT format('CREATE ROLE cdg_etl LOGIN PASSWORD %L', :'etl_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cdg_etl')
\gexec

-- 3. Base de données (CREATE DATABASE n'a pas de IF NOT EXISTS) ------------
--    template0 permet d'imposer l'UTF8 même si template1 est en WIN1252.
SELECT 'CREATE DATABASE comptoirs_dwh OWNER cdg_etl ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'comptoirs_dwh')
\gexec

-- 4. Schémas, dans la nouvelle base ----------------------------------------
\connect comptoirs_dwh

CREATE SCHEMA IF NOT EXISTS staging AUTHORIZATION cdg_etl;
CREATE SCHEMA IF NOT EXISTS dwh     AUTHORIZATION cdg_etl;

-- 5. Vérification ----------------------------------------------------------
SELECT current_database() AS base,
       pg_encoding_to_char(encoding) AS encodage
FROM pg_database WHERE datname = current_database();

SELECT nspname AS schema, pg_get_userbyid(nspowner) AS proprietaire
FROM pg_namespace
WHERE nspname IN ('staging', 'dwh')
ORDER BY nspname;

\echo 'Environnement prêt.'
