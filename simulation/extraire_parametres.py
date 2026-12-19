"""Extrait des fichiers sources les paramètres utilisés par generer_sources.py.

À lancer seulement si les fichiers sources d'origine changent. Écrit dans simulation/ :
  - parametres.json : référentiels, prix de 2025, horaires, moyens de paiement ;
  - totaux_mensuels.csv.gz : par mois, magasin et article, nombre de lignes selon la
    quantité vendue, retours et stock de fin de mois ;
  - tickets_par_jour.csv.gz : nombre de tickets de vente par jour et par magasin.

Prérequis : fichiers d'origine dans data/raw, puis les deux scripts de nettoyage.
Usage : python simulation/extraire_parametres.py
"""
import json
from pathlib import Path

import pandas as pd

DOSSIER = Path(__file__).resolve().parent
RACINE = DOSSIER.parent
REFERENTIELS = RACINE / "data" / "raw" / "referentiels"
PROCESSED = RACINE / "data" / "processed"
QUANTITES = [1, 2, 3, 4, 6]


def lignes_json(df: pd.DataFrame) -> list[dict]:
    """Dates au format ISO et valeurs vides à null."""
    for colonne in df.select_dtypes("datetime"):
        df[colonne] = df[colonne].dt.strftime("%Y-%m-%d")
    return json.loads(df.to_json(orient="records", force_ascii=False))


def ecrire_gz(df: pd.DataFrame, nom: str) -> None:
    # mtime fixe : le fichier ne change que si les données changent
    df.to_csv(DOSSIER / nom, index=False, lineterminator="\n", compression={"method": "gzip", "mtime": 1})


def main() -> None:
    fichiers = sorted((PROCESSED / "ventes").glob("ventes_*.csv"))
    if not fichiers:
        raise SystemExit("Ventes nettoyées absentes : lancer d'abord etl/nettoyage_ventes.py.")
    ventes = pd.concat([pd.read_csv(f, sep=";", dtype={"ean": str}, parse_dates=["date_heure"]) for f in fichiers])
    ventes["mois"] = ventes["date_heure"].dt.strftime("%Y-%m")
    vendu = ventes["quantite"] > 0

    cle = ["mois", "code_magasin", "ean"]
    totaux = ventes[vendu].groupby(cle + ["quantite"]).size().unstack(fill_value=0)
    if list(totaux.columns) != QUANTITES:
        raise ValueError(f"Quantités inattendues : {list(totaux.columns)}")
    totaux.columns = [f"lignes_q{q}" for q in QUANTITES]
    retours = ventes[~vendu].groupby(cle).size().rename("retours")
    stocks = pd.read_csv(PROCESSED / "stocks.csv", sep=";", dtype={"ean": str})
    stocks["mois"] = stocks["date_inventaire"].str[:7]
    totaux = totaux.join(retours, how="outer").fillna(0).astype(int)
    totaux = totaux.join(stocks.set_index(cle)["stock_fin_mois"], how="outer")
    nombres = [c for c in totaux.columns if c != "stock_fin_mois"]
    totaux[nombres] = totaux[nombres].fillna(0).astype(int)
    totaux["stock_fin_mois"] = totaux["stock_fin_mois"].astype("Int64")  # vide si non inventorié
    ecrire_gz(totaux.reset_index(), "totaux_mensuels.csv.gz")

    tickets = ventes[vendu].drop_duplicates("num_ticket")
    par_jour = tickets.groupby([tickets["date_heure"].dt.strftime("%Y-%m-%d").rename("date"), "code_magasin"]).size()
    ecrire_gz(par_jour.rename("tickets").reset_index(), "tickets_par_jour.csv.gz")

    # Horaires : nombre de tickets par tranche de 5 minutes. La tranche de 19:25 ne contient que cette minute.
    tranche = (tickets["date_heure"].dt.hour * 60 + tickets["date_heure"].dt.minute) // 5 * 5
    dimanche = tickets["date_heure"].dt.day_of_week == 6
    horaires = {nom: {str(k): int(v) for k, v in tranche[m].value_counts().sort_index().items()}
                for nom, m in {"semaine": ~dimanche, "dimanche": dimanche}.items()}

    with open(REFERENTIELS / "produits.json", encoding="utf-8") as f:
        produits = json.load(f)
    prix_2025 = ventes[(ventes["date_heure"].dt.year == 2025) & ~ventes["article_non_reference"]]
    prix_2025 = prix_2025.groupby("ean")["prix_unitaire_ttc"].first()
    classeur = pd.read_excel(REFERENTIELS / "magasins.xlsx", sheet_name=None, dtype={"departement": str})
    objectifs = pd.read_excel(REFERENTIELS / "objectifs_ca_ht_2026.xlsx", header=None)
    depuis_octobre = tickets[tickets["date_heure"] >= "2026-10-01"]

    parametres = {
        "produits": produits,
        "prix_2025_ttc": {k: float(v) for k, v in prix_2025.items()},
        "magasins": lignes_json(classeur["magasins"]),
        "historique_regions": lignes_json(classeur["historique_regions"]),
        "objectifs": {
            "titre": objectifs.iloc[0, 0],
            "entete": objectifs.iloc[2].tolist(),
            "lignes": objectifs.iloc[3:].values.tolist(),
        },
        "horaires": horaires,
        "paiements": tickets["mode_paiement"].value_counts(normalize=True).round(4).to_dict(),
        "part_click_collect": round(float((depuis_octobre["canal"] == "click_collect").mean()), 4),
    }
    with open(DOSSIER / "parametres.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(parametres, f, ensure_ascii=False, indent=1)
    for nom in ("parametres.json", "totaux_mensuels.csv.gz", "tickets_par_jour.csv.gz"):
        print(f"{nom} : {(DOSSIER / nom).stat().st_size / 1000:.0f} Ko")


if __name__ == "__main__":
    main()
