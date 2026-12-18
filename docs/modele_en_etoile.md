# Modèle en étoile

Schéma `dwh` de la base `comptoirs_dwh` (PostgreSQL). Créé par `sql/02_dwh.sql`, alimenté par `etl/chargement_dwh.py`.

```mermaid
erDiagram
    dim_date    ||--o{ fait_ventes    : date_key
    dim_produit ||--o{ fait_ventes    : produit_key
    dim_magasin ||--o{ fait_ventes    : magasin_key
    dim_date    ||--o{ fait_stocks    : date_key
    dim_produit ||--o{ fait_stocks    : produit_key
    dim_magasin ||--o{ fait_stocks    : magasin_key
    dim_date    ||--o{ fait_objectifs : date_key
    dim_magasin ||--o{ fait_objectifs : magasin_key

    fait_ventes {
        text num_ticket PK
        smallint num_ligne PK
        int date_key FK
        int produit_key FK
        int magasin_key FK
        text canal
        text mode_paiement
        boolean est_retour
        boolean perimetre_constant
        int quantite
        numeric ca_ht
        numeric remise_ht
        numeric marge_brute
    }
    fait_stocks {
        int date_key PK
        int magasin_key PK
        int produit_key PK
        int stock_fin_mois
        numeric valeur_stock_ht
        boolean est_rupture
    }
    fait_objectifs {
        int date_key PK
        int magasin_key PK
        numeric objectif_ca_ht
    }
    dim_date {
        int date_key PK
        date date_jour
        int annee_mois
        text operation_commerciale
    }
    dim_produit {
        int produit_key PK
        char ean
        text libelle
        text categorie
        numeric taux_tva
        numeric prix_achat_ht
    }
    dim_magasin {
        int magasin_key PK
        text code_magasin
        text region_historique
        text region_actuelle
        date date_debut
        date date_fin
    }
```

Le diagramme montre les colonnes principales. La liste complète, commentée, est dans `sql/02_dwh.sql`.

## Tables

| Table | Grain (une ligne =) | Lignes |
|---|---|---|
| `fait_ventes` | une ligne de ticket de caisse | 930 548 |
| `fait_stocks` | un article, dans un magasin, en fin de mois | 100 523 |
| `fait_objectifs` | un magasin et un mois de 2026 | 144 |
| `dim_date` | un jour, de 2025 à 2026 | 730 |
| `dim_produit` | un article, plus l'article divers | 396 |
| `dim_magasin` | un magasin et une période de rattachement à une région | 16 |

Volumes au chargement des données de janvier 2025 à novembre 2026.

## Choix de modélisation

- **Historique des régions (SCD de type 2).** Arcachon, Lège-Cap-Ferret, Biarritz et La Rochelle ont deux versions, avant et après le 01/07/2026. Chaque vente pointe vers la version en vigueur à sa date. `region_historique` donne l'organisation au moment de la vente, `region_actuelle` celle d'aujourd'hui pour toute la période.
- **Compter les magasins** : utiliser `code_magasin` (12 valeurs), jamais `magasin_key` (16 valeurs).
- **Article divers** : `produit_key = 0`, TVA de 20 %, sans coût d'achat. Il compte dans le CA, pas dans la marge. Pour les analyses par produit, filtrer `est_article_divers = false`.
- **Montants calculés au chargement** : CA HT, remise HT, coût et marge sont stockés dans `fait_ventes`, à 6 décimales. La règle n'est écrite qu'une fois, et les sommes ne dérivent pas à cause des arrondis.
- **Coût d'achat** : le référentiel ne donne que le coût actuel, appliqué à toute la période. `cout_achat_ht` est enregistré sur chaque ligne de vente : si l'historique des coûts devient disponible, seul le chargement changera, pas le modèle.
- **Périmètre constant** : `perimetre_constant` exclut les magasins ouverts depuis 2025 (Talence) et Bordeaux Chartrons en février, les deux années. Une nouvelle ouverture ou fermeture demande de revoir cette règle dans `sql/03_chargement_dwh.sql`.
- **Stocks** : ce sont des photos de fin de mois. Ne pas les additionner d'un mois à l'autre.
- **Objectifs** : ajoutés aux deux tables de faits demandées, pour calculer le taux d'atteinte. Ils sont rattachés au premier jour du mois et ne se comparent aux ventes qu'au mois ou au-delà.
- **Canal, mode de paiement et numéro de ticket** restent dans `fait_ventes` : ils n'ont aucun attribut qui justifierait une dimension.
- **Click & collect** : le canal n'est suivi que depuis le 01/10/2026. Avant cette date, toutes les lignes portent `magasin`.
- **Opérations commerciales** : les dates de 2025 et 2026 sont écrites dans `sql/03_chargement_dwh.sql`. Elles sont à compléter chaque année.

## Formules de référence

| Indicateur | Calcul |
|---|---|
| Taux de marge | `sum(marge_brute)` / `sum(ca_ht)` hors article divers |
| Tickets de vente | `count(distinct num_ticket)` où `est_retour = false` |
| Panier moyen | `sum(ca_ht)` / tickets de vente |
| Évolution à périmètre constant | `sum(ca_ht)` N / N-1 où `perimetre_constant = true`, sur les mêmes mois |
| Taux d'atteinte | `sum(ca_ht)` / `sum(objectif_ca_ht)`, sur les mois déjà vendus |
| Taux de rupture | lignes `est_rupture` / lignes où `article_arrete = false` |

## Contrôles

Le chargement se fait dans une seule transaction. Il est annulé si un contrôle échoue :
- nombre de lignes de chaque table égal à celui de la source ;
- CA HT et marge brute égaux, à 0,50 € près, à un calcul indépendant fait en Python depuis les fichiers ;
- périodes de région sans trou ni chevauchement, et une seule version actuelle par magasin ;
- toute vente rattachée à une date, un produit et un magasin (clés étrangères et `NOT NULL`).
