"""Nettoyage des inventaires de fin de mois (data/raw/stocks/stock_<MAGASIN>.xlsx).

Rejouable : relit tous les fichiers bruts et réécrit data/processed/stocks.csv.
Les fichiers bruts ne sont jamais modifiés.

Traitements :
  1. Noms de colonnes harmonisés (stock_LRO1.xlsx utilise d'autres intitulés).
  2. EAN lu comme du texte sur 13 chiffres (stocké en nombre dans certains fichiers).
  3. Code magasin ajouté, tiré du nom du fichier.
  4. Regroupement des fichiers en un seul CSV, dates au format ISO (AAAA-MM-JJ).

Le script s'arrête avec un message clair si une colonne est inconnue, si un EAN
est invalide, si un stock est négatif ou si un inventaire apparaît en double.

Usage : python etl/nettoyage_stocks.py
"""
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
SOURCE = RACINE / "data" / "raw" / "stocks"
SORTIE = RACINE / "data" / "processed" / "stocks.csv"

# Intitulés rencontrés dans les fichiers -> nom standard.
RENOMMAGE = {
    "date_inventaire": "date_inventaire",
    "Date": "date_inventaire",
    "ean": "ean",
    "Code EAN": "ean",
    "libelle": "libelle",
    "Désignation": "libelle",
    "stock_fin_mois": "stock_fin_mois",
    "Qté en stock": "stock_fin_mois",
}
COLONNES = ["date_inventaire", "code_magasin", "ean", "libelle", "stock_fin_mois"]
CLE = ["date_inventaire", "code_magasin", "ean"]


def normaliser_ean(valeur) -> str:
    """Rend un EAN sous forme de texte à 13 chiffres, qu'il soit lu en texte ou en nombre."""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return str(valeur).strip().zfill(13)


def lire(fichier: Path) -> pd.DataFrame:
    code_magasin = fichier.stem.removeprefix("stock_")
    df = pd.read_excel(fichier, sheet_name=0, dtype=object)

    inconnues = [c for c in df.columns if c not in RENOMMAGE]
    if inconnues:
        raise ValueError(f"{fichier.name} : colonnes inconnues {inconnues}")
    df = df.rename(columns=RENOMMAGE)
    manquantes = set(RENOMMAGE.values()) - set(df.columns)
    if manquantes:
        raise ValueError(f"{fichier.name} : colonnes manquantes {sorted(manquantes)}")

    df["code_magasin"] = code_magasin
    df["ean"] = df["ean"].map(normaliser_ean)
    df["libelle"] = df["libelle"].astype(str).str.strip()
    df["date_inventaire"] = pd.to_datetime(df["date_inventaire"], errors="raise").dt.normalize()
    df["stock_fin_mois"] = pd.to_numeric(df["stock_fin_mois"], errors="raise")

    erreurs = []
    if not df["ean"].str.fullmatch(r"\d{13}").all():
        erreurs.append(f"EAN invalides : {df.loc[~df['ean'].str.fullmatch(r'\d{13}'), 'ean'].head(3).tolist()}")
    if (df["stock_fin_mois"] % 1 != 0).any():
        erreurs.append("stocks non entiers")
    if (df["stock_fin_mois"] < 0).any():
        erreurs.append(f"{int((df['stock_fin_mois'] < 0).sum())} stocks négatifs")
    if not df["date_inventaire"].dt.is_month_end.all():
        erreurs.append("dates d'inventaire hors fin de mois")
    if erreurs:
        raise ValueError(f"{fichier.name} : " + " ; ".join(erreurs))

    df["stock_fin_mois"] = df["stock_fin_mois"].astype("int64")
    return df[COLONNES]


def main() -> None:
    fichiers = sorted(SOURCE.glob("stock_*.xlsx"))
    if not fichiers:
        raise SystemExit(f"Aucun fichier dans {SOURCE}")

    morceaux = []
    for fichier in fichiers:
        df = lire(fichier)
        print(f"{fichier.name} : {len(df)} lignes, "
              f"{df['date_inventaire'].min():%Y-%m} à {df['date_inventaire'].max():%Y-%m}")
        morceaux.append(df)
    stocks = pd.concat(morceaux, ignore_index=True)

    doublons = stocks.duplicated(CLE, keep=False)
    if doublons.any():
        raise ValueError(f"{int(doublons.sum())} lignes en double sur {CLE}")

    stocks = stocks.sort_values(CLE, ignore_index=True)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    stocks.to_csv(SORTIE, sep=";", index=False, encoding="utf-8",
                  date_format="%Y-%m-%d", lineterminator="\n")
    print(f"{len(fichiers)} fichiers, {len(stocks)} lignes écrites dans {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
