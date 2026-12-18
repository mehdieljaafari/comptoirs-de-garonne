"""Chargement du datamart PostgreSQL (schémas staging puis dwh).

Rejouable : chaque exécution recharge tout, dans une seule transaction. Si une
étape ou un contrôle échoue, rien n'est modifié et l'ancien contenu est conservé.

Étapes :
  1. Création des tables si elles n'existent pas (sql/01_staging.sql, sql/02_dwh.sql).
  2. Copie des fichiers nettoyés et des référentiels dans staging.
  3. Alimentation du modèle en étoile (sql/03_chargement_dwh.sql).
  4. Contrôles (sql/04_controles.sql), plus CA HT et marge recalculés en Python.

Prérequis : sql/00_init.sql, les deux scripts de nettoyage et un fichier .env
(voir .env.example).

Usage : python etl/chargement_dwh.py
"""
import io
import json
import os
from pathlib import Path

import pandas as pd
import psycopg2
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parents[1]
SQL = RACINE / "sql"
REFERENTIELS = RACINE / "data" / "raw" / "referentiels"
VENTES = RACINE / "data" / "processed" / "ventes"
STOCKS = RACINE / "data" / "processed" / "stocks.csv"

TVA_DIVERS = 20.0
TOLERANCE_EUROS = 0.5  # arrondis au millionième d'euro par ligne dans fait_ventes


def connexion():
    load_dotenv(RACINE / ".env")
    if not os.getenv("PG_PASSWORD"):
        raise SystemExit("PG_PASSWORD absent : copier .env.example en .env et le renseigner.")
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"), port=os.getenv("PG_PORT", "5432"),
        dbname=os.getenv("PG_DB", "comptoirs_dwh"), user=os.getenv("PG_USER", "cdg_etl"),
        password=os.environ["PG_PASSWORD"],
    )


def executer_fichier(cur, nom: str) -> None:
    cur.execute((SQL / nom).read_text(encoding="utf-8"))


def copier(cur, table: str, flux) -> None:
    """Copie un CSV (séparateur ;) dans staging. L'ordre des colonnes vient de l'en-tête."""
    colonnes = flux.readline().strip().split(";")
    flux.seek(0)
    cur.copy_expert(
        f"COPY staging.{table} ({', '.join(colonnes)}) FROM STDIN "
        "WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8')", flux)


def copier_df(cur, table: str, df: pd.DataFrame) -> None:
    flux = io.StringIO()
    df.to_csv(flux, sep=";", index=False, lineterminator="\n")
    flux.seek(0)
    copier(cur, table, flux)


def lire_produits() -> pd.DataFrame:
    with open(REFERENTIELS / "produits.json", encoding="utf-8") as f:
        return pd.DataFrame(json.load(f)["articles"])


def lire_objectifs() -> pd.DataFrame:
    # Format « budget » : titre sur deux lignes, puis un mois par colonne.
    df = pd.read_excel(REFERENTIELS / "objectifs_ca_ht_2026.xlsx", header=2)
    df = df.melt(id_vars=["code_magasin", "nom_magasin"], var_name="mois", value_name="objectif_ca_ht")
    df["mois"] = pd.to_datetime(df["mois"], format="%m/%Y")
    return df[["code_magasin", "mois", "objectif_ca_ht"]]


def charger_staging(cur, fichiers_ventes: list[Path], produits: pd.DataFrame) -> None:
    cur.execute("TRUNCATE staging.ventes, staging.stocks, staging.produits, "
                "staging.magasins, staging.historique_regions, staging.objectifs")
    for fichier in fichiers_ventes:
        with open(fichier, encoding="utf-8") as f:
            copier(cur, "ventes", f)
    with open(STOCKS, encoding="utf-8") as f:
        copier(cur, "stocks", f)

    classeur = pd.read_excel(REFERENTIELS / "magasins.xlsx", sheet_name=["magasins", "historique_regions"])
    magasins = classeur["magasins"]
    magasins["ouvert_dimanche"] = magasins["ouvert_dimanche"].map({"oui": True, "non": False})
    copier_df(cur, "magasins", magasins)
    copier_df(cur, "historique_regions", classeur["historique_regions"])
    copier_df(cur, "produits", produits)
    copier_df(cur, "objectifs", lire_objectifs())


def montants_attendus(fichiers_ventes: list[Path], produits: pd.DataFrame) -> tuple[float, float]:
    """CA HT et marge brute recalculés depuis les fichiers, sans passer par la base."""
    colonnes = ["ean", "quantite", "prix_unitaire_ttc", "remise_ttc"]
    v = pd.concat([pd.read_csv(f, sep=";", usecols=colonnes, dtype={"ean": str}) for f in fichiers_ventes])
    v = v.merge(produits[["ean", "taux_tva", "prix_achat_ht"]], on="ean", how="left")
    ca = (v["prix_unitaire_ttc"] * v["quantite"] - v["remise_ttc"]) / (1 + v["taux_tva"].fillna(TVA_DIVERS) / 100)
    return ca.sum(), (ca - v["prix_achat_ht"] * v["quantite"]).sum()


def controler(cur, fichiers_ventes: list[Path], produits: pd.DataFrame) -> None:
    executer_fichier(cur, "04_controles.sql")
    controles = [(nom, float(attendu), float(obtenu), 0.0) for nom, attendu, obtenu in cur.fetchall()]

    cur.execute("SELECT sum(ca_ht), sum(marge_brute) FROM dwh.fait_ventes")
    for nom, attendu, obtenu in zip(["CA HT (€)", "Marge brute (€)"], montants_attendus(fichiers_ventes, produits), cur.fetchone()):
        controles.append((nom, attendu, float(obtenu), TOLERANCE_EUROS))

    echecs = []
    for nom, attendu, obtenu, tolerance in controles:
        conforme = abs(attendu - obtenu) <= tolerance
        print(f"  {'OK    ' if conforme else 'ÉCHEC '} {nom} : attendu {attendu:,.2f}, obtenu {obtenu:,.2f}")
        if not conforme:
            echecs.append(nom)
    if echecs:
        raise ValueError(f"Contrôles en échec, chargement annulé : {', '.join(echecs)}")


def main() -> None:
    fichiers_ventes = sorted(VENTES.glob("ventes_*.csv"))
    if not fichiers_ventes or not STOCKS.exists():
        raise SystemExit("Fichiers nettoyés absents : lancer d'abord nettoyage_ventes.py et nettoyage_stocks.py.")
    produits = lire_produits()

    conn = connexion()
    try:
        with conn, conn.cursor() as cur:  # valide à la sortie, annule en cas d'erreur
            executer_fichier(cur, "01_staging.sql")
            executer_fichier(cur, "02_dwh.sql")
            print("Copie dans staging...")
            charger_staging(cur, fichiers_ventes, produits)
            cur.execute("ANALYZE staging.ventes")
            print("Alimentation du modèle en étoile...")
            executer_fichier(cur, "03_chargement_dwh.sql")
            print("Contrôles :")
            controler(cur, fichiers_ventes, produits)
            cur.execute("ANALYZE dwh.fait_ventes, dwh.fait_stocks, dwh.fait_objectifs, "
                        "dwh.dim_date, dwh.dim_produit, dwh.dim_magasin")
    finally:
        conn.close()
    print("Datamart chargé.")


if __name__ == "__main__":
    main()
