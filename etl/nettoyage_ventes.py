"""Nettoyage des tickets de caisse bruts (data/raw/ventes_caisse/*.csv).

Rejouable : relit tous les fichiers bruts et réécrit data/processed/ventes/
à l'identique. Les fichiers bruts ne sont jamais modifiés.

Traitements :
  1. Schéma unique : colonne `canal` ajoutée (valeur `magasin`) aux fichiers
     antérieurs à octobre 2026 ; dates converties au format ISO
     (AAAA-MM-JJ HH:MM:SS) ; décimales avec un point.
  2. Suppression des lignes en double exact (même ticket, même ligne).
  3. Détection des jours sans ventes d'un magasin (rapport uniquement).
  4. Drapeau `article_non_reference` pour l'EAN 0000000000000 (ARTICLE DIVERS).
  5. Drapeau `heure_plafonnee` pour les lignes horodatées à 19:25:xx
     (ventes après fermeture ramenées à 19:25 par la caisse).

Usage : python etl/nettoyage_ventes.py
"""
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
SOURCE = RACINE / "data" / "raw" / "ventes_caisse"
SORTIE = RACINE / "data" / "processed" / "ventes"
RAPPORT = RACINE / "data" / "processed" / "rapport_nettoyage_ventes.md"

EAN_NON_REFERENCE = "0000000000000"
MINUTE_PLAFOND = "19:25"
TROU_MIN_JOURS = 3  # nb minimal de jours consécutifs manquants à signaler

COLONNES = [
    "num_ticket", "num_ligne", "date_heure", "code_magasin", "canal", "ean",
    "libelle_caisse", "quantite", "prix_unitaire_ttc", "remise_ttc",
    "mode_paiement", "article_non_reference", "heure_plafonnee",
]
CLE = ["num_ticket", "num_ligne"]


def lire(fichier: Path) -> pd.DataFrame:
    df = pd.read_csv(fichier, sep=";", dtype=str, keep_default_na=False, encoding="utf-8")
    if "canal" not in df.columns:
        df.insert(df.columns.get_loc("code_magasin") + 1, "canal", "magasin")

    # Deux formats coexistent selon la période : on essaie les deux, sans deviner.
    fr = pd.to_datetime(df["date_heure"], format="%d/%m/%Y %H:%M:%S", errors="coerce")
    iso = pd.to_datetime(df["date_heure"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    dates = fr.fillna(iso)
    if dates.isna().any():
        exemples = df.loc[dates.isna(), "date_heure"].head(3).tolist()
        raise ValueError(f"{fichier.name} : dates illisibles, ex. {exemples}")
    df["date_heure"] = dates

    for col in ["prix_unitaire_ttc", "remise_ttc"]:
        df[col] = pd.to_numeric(df[col].str.replace(",", ".", regex=False), errors="raise")
    for col in ["num_ligne", "quantite"]:
        df[col] = pd.to_numeric(df[col], errors="raise").astype("int64")
    return df


def jours_manquants(df: pd.DataFrame) -> list[tuple[str, str, str, int]]:
    """Périodes d'au moins TROU_MIN_JOURS jours où un magasin n'a aucune vente
    alors que d'autres magasins vendent (jours d'ouverture réels du réseau)."""
    jours = df["date_heure"].dt.normalize()
    ouverts_reseau = pd.DatetimeIndex(sorted(jours.unique()))
    trous = []
    for mag, jours_mag in jours.groupby(df["code_magasin"]):
        presents = set(jours_mag.unique())
        # Jours de la semaine où ce magasin vend habituellement (ex. pas le dimanche).
        jours_semaine = set(pd.DatetimeIndex(list(presents)).dayofweek)
        periode = ouverts_reseau[(ouverts_reseau >= min(presents)) & (ouverts_reseau <= max(presents))]
        attendus = [j for j in periode if j.dayofweek in jours_semaine]
        manquants = [j for j in attendus if j not in presents]
        # Regroupe les jours manquants consécutifs (dans la liste des jours attendus).
        rang = {j: i for i, j in enumerate(attendus)}
        bloc: list[pd.Timestamp] = []
        for j in manquants + [None]:
            if j is not None and bloc and rang[j] == rang[bloc[-1]] + 1:
                bloc.append(j)
                continue
            if len(bloc) >= TROU_MIN_JOURS:
                trous.append((mag, bloc[0].date().isoformat(), bloc[-1].date().isoformat(), len(bloc)))
            bloc = [j] if j is not None else []
    return trous


def main() -> None:
    fichiers = sorted(SOURCE.glob("ventes_*.csv"))
    if not fichiers:
        raise SystemExit(f"Aucun fichier dans {SOURCE}")
    SORTIE.mkdir(parents=True, exist_ok=True)

    lignes_rapport = []
    tous = []
    total_brut = total_doublons = 0
    for fichier in fichiers:
        df = lire(fichier)
        n_brut = len(df)
        doublons = df.duplicated(keep="first")
        df = df.loc[~doublons].copy()
        if df.duplicated(CLE).any():
            raise ValueError(f"{fichier.name} : même (ticket, ligne) avec des contenus différents")

        df["article_non_reference"] = df["ean"] == EAN_NON_REFERENCE
        df["heure_plafonnee"] = df["date_heure"].dt.strftime("%H:%M") == MINUTE_PLAFOND

        df[COLONNES].to_csv(
            SORTIE / fichier.name, sep=";", index=False, encoding="utf-8",
            date_format="%Y-%m-%d %H:%M:%S", float_format="%.2f", lineterminator="\n",
        )
        total_brut += n_brut
        total_doublons += int(doublons.sum())
        lignes_rapport.append(
            f"| {fichier.name} | {n_brut} | {int(doublons.sum())} | {len(df)} "
            f"| {int(df['article_non_reference'].sum())} | {int(df['heure_plafonnee'].sum())} |"
        )
        tous.append(df[["date_heure", "code_magasin"]])

    trous = jours_manquants(pd.concat(tous, ignore_index=True))

    rapport = [
        "# Rapport de nettoyage des ventes",
        "",
        "Généré par `etl/nettoyage_ventes.py`. Fichiers propres : `data/processed/ventes/`.",
        "",
        "| Fichier | Lignes brutes | Doublons supprimés | Lignes propres | Articles non référencés | Heures plafonnées 19:25 |",
        "|---|---|---|---|---|---|",
        *lignes_rapport,
        f"| **Total** | {total_brut} | {total_doublons} | {total_brut - total_doublons} | | |",
        "",
        f"## Périodes sans ventes (≥ {TROU_MIN_JOURS} jours d'ouverture consécutifs)",
        "",
    ]
    if trous:
        rapport += ["| Magasin | Du | Au | Jours |", "|---|---|---|---|"]
        rapport += [f"| {m} | {d} | {f} | {n} |" for m, d, f, n in trous]
    else:
        rapport.append("Aucune.")
    RAPPORT.write_text("\n".join(rapport) + "\n", encoding="utf-8")

    print(f"{len(fichiers)} fichiers traités : {total_brut} lignes brutes, "
          f"{total_doublons} doublons supprimés, {total_brut - total_doublons} lignes écrites.")
    for m, d, f, n in trous:
        print(f"Trou de ventes : {m} du {d} au {f} ({n} jours)")
    print(f"Rapport : {RAPPORT.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
