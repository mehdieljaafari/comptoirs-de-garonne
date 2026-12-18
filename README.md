# comptoirs-de-garonne
Projet BI de bout en bout sur une enseigne fictive d'épiceries fines : ETL Python rejouable vers PostgreSQL, modèle en étoile (ventes, stocks, SCD2 régions) et tableau de bord Power BI.

## Charger le datamart

Prérequis : Python, PostgreSQL (psql 15 ou plus) et les fichiers sources dans `data/raw/`. Commandes PowerShell, depuis la racine du projet :

```powershell
pip install -r requirements.txt

# Une seule fois : rôle, base et schémas
$env:CDG_ETL_PASSWORD = "ton_mot_de_passe"
psql -U postgres -d postgres -f sql/00_init.sql
Copy-Item .env.example .env    # puis renseigner PG_PASSWORD avec le même mot de passe

# À chaque nouvel export
python etl/nettoyage_ventes.py
python etl/nettoyage_stocks.py
python etl/chargement_dwh.py
```

Le modèle est décrit dans [docs/modele_en_etoile.md](docs/modele_en_etoile.md).
