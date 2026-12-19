# Comptoirs de Garonne : pilotage des ventes

Projet décisionnel de bout en bout pour une enseigne d'épiceries fines et de caves : 12 magasins et 395 articles. Il part d'exports de caisse et de fichiers Excel hétérogènes, et aboutit à un tableau de bord fiable et à des recommandations pour la direction.

> **Données fictives**, créées pour un projet de portfolio. L'enseigne, les magasins, les produits et les chiffres sont inventés.

![Page Synthèse du tableau de bord : chiffre d'affaires, évolution, marge, panier moyen, objectifs, régions et catégories](docs/images/synthese.png)

## Le besoin

La direction consolidait chaque mois ses chiffres à la main, avec des écarts d'un tableau à l'autre. Elle a demandé un datamart des ventes et un tableau de bord rafraîchi chaque mois. Le détail est dans le [cahier des charges](LISEZ-MOI_cahier_des_charges.md).

## Les principaux résultats

Période : janvier à novembre 2026, comparée à janvier-novembre 2025.

- **7,46 M€ de chiffre d'affaires HT, soit +10,5 %**, mais +6,2 % à magasins comparables. La hausse vient surtout des prix : les quantités n'augmentent que de 0,8 %.
- **Objectifs atteints à 99,6 %.** Talence, ouvert en septembre 2025, explique l'écart à lui seul, avec un objectif peut-être trop haut.
- **Les soldes et la foire aux vins font perdre de la marge.** Il aurait fallu vendre 38 à 50 % de plus pour compenser les remises ; les quantités n'ont varié que de −1,9 à +2,3 %.
- **La hausse du taux de marge n'est pas prouvée** : les données ne contiennent que le coût d'achat actuel.

Les recommandations sont dans la [note de synthèse](docs/note_de_synthese.md), qui tient sur une page.

## Le tableau de bord

**Magasins et objectifs** : quels magasins ont besoin d'aide ?

![Page Magasins et objectifs : taux d'atteinte par magasin et par mois, écarts en euros et fréquentation](docs/images/magasins.png)

**Produits et opérations** : que vendre, et les remises sont-elles utiles ?

![Page Produits et opérations : articles les plus et les moins vendus, plus fortes variations, effet des opérations commerciales](docs/images/produits.png)

**Stocks et click & collect** : quels stocks vérifier, et que pèse le click & collect ?

![Page Stocks et click & collect : articles à stock zéro, jours de stock restants par magasin et taux de rupture par mois](docs/images/stocks.png)

## Comment c'est construit

```mermaid
flowchart LR
    A["Sources<br>CSV, Excel, JSON"] --> B["Nettoyage<br>Python, pandas"]
    B --> C["Staging<br>PostgreSQL"]
    A -->|Référentiels| C
    C --> D["Modèle en étoile<br>PostgreSQL"]
    D --> E["Tableau de bord<br>Power BI"]
    B --> F["Analyse<br>Jupyter"]
```

- **ETL rejouable** : 930 757 lignes de vente et 100 523 lignes de stock. Le chargement se fait dans une seule transaction, annulée si un contrôle échoue.
- **Modèle en étoile** : trois tables de faits (ventes, stocks, objectifs) et trois dimensions. L'historique des régions (SCD de type 2) permet d'analyser l'organisation actuelle ou celle du moment de la vente.
- **Effet des remises** : mesuré par différence de différences, avec un groupe témoin et un test sur des périodes sans opération.
- **Contrôle du tableau de bord** : les valeurs des visuels ont été recalculées depuis les fichiers bruts, sous neuf combinaisons de filtres.

## Les livrables

| Livrable | Fichier |
|---|---|
| Note de synthèse | [docs/note_de_synthese.md](docs/note_de_synthese.md) |
| Analyse et recommandations détaillées | [notebooks/exploration.ipynb](notebooks/exploration.ipynb) |
| Tableau de bord Power BI | [powerbi/](powerbi/) |
| Mesures et lexique | [docs/mesures_power_bi.md](docs/mesures_power_bi.md) |
| Modèle en étoile | [docs/modele_en_etoile.md](docs/modele_en_etoile.md) |
| Journal des contrôles qualité | [docs/journal_qualite.md](docs/journal_qualite.md) |
| Scripts ETL | [etl/](etl/) et [sql/](sql/) |
| Générateur de fichiers sources | [simulation/](simulation/) |

## Lancer le projet

**Prérequis** : Python, PostgreSQL avec psql 15 ou plus, et Power BI Desktop.

Commandes PowerShell, depuis la racine du projet :

```powershell
pip install -r requirements.txt

# Une seule fois : fichiers sources, écrits dans data/raw
python simulation/generer_sources.py             # données équivalentes : les résultats varient un peu

# Une seule fois : rôle, base et schémas
$env:CDG_ETL_PASSWORD = "ton_mot_de_passe"       # mot de passe à inventer pour le compte cdg_etl
psql -U postgres -d postgres -f sql/00_init.sql  # demande le mot de passe administrateur de PostgreSQL
Copy-Item .env.example .env                      # puis y mettre le mot de passe de cdg_etl dans PG_PASSWORD

# À chaque nouvel export
python etl/nettoyage_ventes.py
python etl/nettoyage_stocks.py
python etl/chargement_dwh.py
```

Ouvrir ensuite `powerbi/cdg_pbip.pbip` et cliquer sur **Actualiser**. Le rapport se connecte à `localhost:5432`, base `comptoirs_dwh`, avec le compte `cdg_etl`.

### Des fichiers sources équivalents, pas identiques

> **Les résultats varieront forcément un peu.** Les données générées ne sont pas exactement celles d'origine : les chiffres obtenus seront légèrement différents de ceux du README, des captures, du notebook et de la note de synthèse.

Les fichiers d'origine (115 Mo) ne sont pas versionnés. Le script `simulation/generer_sources.py` en produit d'équivalents, avec le même format et les mêmes anomalies :

- **Repris à l'identique** : référentiels, objectifs, stocks de fin de mois, nombre de tickets par jour et par magasin, quantités vendues par mois, magasin et article.
- **Simulé** : composition des tickets, heures, remises, moyens de paiement et canal.

Les indicateurs principaux (CA, évolutions, marge, panier moyen, atteinte des objectifs) sont les mêmes aux arrondis près. L'effet mesuré des opérations commerciales dépend davantage du hasard : il varie de quelques points et peut sortir légèrement de la marge d'erreur indiquée, sans jamais approcher la hausse nécessaire pour compenser les remises. Le script ne remplace jamais des fichiers déjà présents, sauf avec l'option `--ecraser`.
