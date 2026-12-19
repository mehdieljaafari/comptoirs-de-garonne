"""Génère les fichiers sources du projet dans data/raw.

Les fichiers ont le format des originaux, leurs anomalies comprises, mais ne leur sont
pas identiques :
  - repris à l'identique : référentiels, objectifs, stocks de fin de mois, nombre de
    tickets par jour et par magasin, quantités vendues par mois, magasin et article ;
  - simulé : composition des tickets, heures, remises, moyens de paiement, canal et prix
    des articles divers.

Les résultats par mois, magasin et article sont donc très proches de ceux du projet, sans
être égaux. À graine égale, deux exécutions produisent les mêmes ventes.

Anomalies reproduites : changement de format au 01/10/2026, journée du 14/03/2026 en
double à Mérignac, articles divers, heures regroupées à 19:25, intitulés différents à
La Rochelle, EAN enregistrés comme des nombres à Biarritz.

Usage : python simulation/generer_sources.py [--sortie DOSSIER] [--graine N] [--ecraser]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook

DOSSIER = Path(__file__).resolve().parent
EAN_DIVERS = "0000000000000"
QUANTITES = np.array([1, 2, 3, 4, 6])
MAJ_CAISSE = "2026-10"  # nouveau format de date et suivi du canal
JOUR_EN_DOUBLE = ("2026-03", "MER1-260314")

VINS = ["Vins rouges", "Vins blancs et rosés"]
# (début, fin, catégories, taux, part des lignes remisées), chaque année
OPERATIONS = [
    ("01-08", "02-03", VINS, 0.20, 0.60),
    ("09-15", "09-28", VINS + ["Champagnes et effervescents"], 0.15, 0.69),
]
TAUX_PERMANENT, PART_PERMANENTE = 0.10, 0.050


def composer_tickets(rng, articles, quantites, jours_tickets, valide_du, valide_au, divers):
    """Répartit les lignes de vente d'un magasin et d'un mois dans ses tickets.

    Chaque ticket a au moins une ligne. Un article n'est vendu qu'entre sa création et son
    arrêt, et n'apparaît qu'une fois par ticket. Renvoie (ticket, article, quantité).
    """
    nb_lignes, nb_tickets = len(articles), len(jours_tickets)
    if nb_lignes < nb_tickets:
        raise ValueError("moins de lignes que de tickets")
    ticket = np.concatenate([np.arange(nb_tickets), rng.integers(nb_tickets, size=nb_lignes - nb_tickets)])
    jour = jours_tickets[ticket]

    # Articles créés ou arrêtés en cours de mois : placés d'abord, sur des jours possibles
    contraint = (valide_du[articles] > jour.min()) | (valide_au[articles] < jour.max())
    libre = np.ones(nb_lignes, dtype=bool)
    place = np.empty(nb_lignes, dtype=int)  # emplacement -> ligne
    for a in np.unique(articles[contraint]):
        lignes = np.flatnonzero(articles == a)
        possibles = rng.permutation(np.flatnonzero(libre & (jour >= valide_du[a]) & (jour <= valide_au[a])))
        _, premiers = np.unique(ticket[possibles], return_index=True)  # un seul emplacement par ticket
        choix = rng.choice(possibles[premiers], size=len(lignes), replace=False)
        place[choix], libre[choix] = lignes, False
    place[libre] = rng.permutation(np.flatnonzero(~contraint))

    # Un article en double dans un ticket est échangé avec une autre ligne du mois
    echangeables = np.flatnonzero(~contraint[place])
    for _ in range(200):
        cle = pd.Series(ticket * (len(valide_du) + 1) + articles[place])
        doublons = np.flatnonzero(cle.duplicated().to_numpy() & (articles[place] != divers) & ~contraint[place])
        if not len(doublons):
            break
        for i in doublons:
            j = rng.choice(echangeables)
            place[i], place[j] = place[j], place[i]
    return ticket, articles[place], quantites[place]


def generer_ventes(rng, parametres, totaux, tickets_jour, sortie: Path) -> int:
    produits = pd.DataFrame(parametres["produits"]["articles"])
    divers = len(produits)  # indice réservé à l'article saisi à la main
    eans = np.append(produits["ean"].to_numpy(dtype=object), EAN_DIVERS)
    libelles = np.append(produits["libelle"].to_numpy(dtype=object), "ARTICLE DIVERS")
    categories = np.append(produits["categorie"].to_numpy(dtype=object), "")
    prix = {
        2026: np.append(produits["prix_vente_ttc"].to_numpy(dtype=float), np.nan),
        2025: np.append(produits["ean"].map(parametres["prix_2025_ttc"]).to_numpy(dtype=float), np.nan),
    }
    valide_du = np.append(pd.to_datetime(produits["date_creation"]).to_numpy("datetime64[D]"), np.datetime64("1900-01-01"))
    valide_au = np.append(pd.to_datetime(produits["date_arret"]).fillna(pd.Timestamp("2100-01-01")).to_numpy("datetime64[D]"),
                          np.datetime64("2100-01-01"))
    indice = {ean: i for i, ean in enumerate(eans)}
    totaux = totaux.assign(article=totaux["ean"].map(indice))
    horaires = {nom: (np.array(list(h), dtype=int), np.array(list(h.values())) / sum(h.values()))
                for nom, h in parametres["horaires"].items()}
    paiements = list(parametres["paiements"])
    parts_paiement = np.array(list(parametres["paiements"].values()))
    parts_paiement = parts_paiement / parts_paiement.sum()

    nb_total = 0
    for mois, totaux_mois in totaux.groupby("mois"):
        lots, premier_ticket = [], 0
        for magasin, t in totaux_mois.groupby("code_magasin"):
            compte = t[[f"lignes_q{q}" for q in QUANTITES]].to_numpy()
            if not compte.sum():
                continue
            articles = np.repeat(np.repeat(t["article"].to_numpy(), len(QUANTITES)), compte.ravel())
            quantites = np.repeat(np.tile(QUANTITES, len(t)), compte.ravel())
            tj = tickets_jour[(tickets_jour["code_magasin"] == magasin) & (tickets_jour["date"].str[:7] == mois)]
            jours = np.repeat(tj["date"].to_numpy(dtype="datetime64[D]"), tj["tickets"])
            ticket, article, quantite = composer_tickets(rng, articles, quantites, jours, valide_du, valide_au, divers)

            # Retours : un ticket d'une seule ligne, un jour où l'article est en vente
            rendus = np.repeat(t["article"].to_numpy(), t["retours"].to_numpy())
            jours_retour = np.array([rng.choice(jours[(jours >= valide_du[a]) & (jours <= valide_au[a])]) for a in rendus],
                                    dtype="datetime64[D]")
            ticket = np.concatenate([ticket, len(jours) + np.arange(len(rendus))])
            jours = np.concatenate([jours, jours_retour])
            lots.append(pd.DataFrame({
                "ticket": ticket + premier_ticket, "code_magasin": magasin, "jour": jours[ticket],
                "article": np.concatenate([article, rendus]),
                "quantite": np.concatenate([quantite, np.full(len(rendus), -1)]),
            }))
            premier_ticket += len(jours)
        v = pd.concat(lots, ignore_index=True)
        n = premier_ticket

        # Une heure, un moyen de paiement et un canal par ticket
        entete = v.drop_duplicates("ticket").set_index("ticket").sort_index()
        dimanche = (pd.DatetimeIndex(entete["jour"]).day_of_week == 6)
        minute = np.empty(n, dtype=int)
        for nom, masque in {"semaine": ~dimanche, "dimanche": dimanche}.items():
            debuts, parts = horaires[nom]
            tranche = rng.choice(debuts, size=masque.sum(), p=parts)
            # après 19:25, la caisse regroupe tout sur cette minute
            minute[masque] = tranche + np.where(tranche == 19 * 60 + 25, 0, rng.integers(5, size=masque.sum()))
        entete["minute"], entete["hasard"] = minute, rng.random(n)
        entete["date_heure"] = (entete["jour"] + pd.to_timedelta(minute, unit="min")
                                + pd.to_timedelta(rng.integers(60, size=n), unit="s"))
        entete["mode_paiement"] = np.where(entete["quantite"] < 0, "Avoir", rng.choice(paiements, size=n, p=parts_paiement))
        entete["canal"] = np.where(rng.random(n) < parametres["part_click_collect"], "click_collect", "magasin")
        # Numérotation à la minute : deux tickets d'une même minute peuvent être inversés
        entete = entete.sort_values(["code_magasin", "jour", "minute", "hasard"])
        numero = entete.groupby(["code_magasin", "jour"]).cumcount() + 1
        entete["num_ticket"] = (entete["code_magasin"] + "-" + entete["jour"].dt.strftime("%y%m%d") + "-"
                                + numero.astype(str).str.zfill(4))
        v = v[["ticket", "article", "quantite"]].join(
            entete[["code_magasin", "jour", "date_heure", "mode_paiement", "canal", "num_ticket"]], on="ticket")

        # Prix et remises
        a, vendu = v["article"].to_numpy(), v["quantite"].to_numpy() > 0
        est_divers = a == divers
        v["prix_unitaire_ttc"] = np.where(est_divers, rng.integers(20, 251, size=len(v)) / 10, prix[int(mois[:4])][a])
        taux = np.where(vendu & ~est_divers & (rng.random(len(v)) < PART_PERMANENTE), TAUX_PERMANENT, 0.0)
        jour_mois = v["jour"].dt.strftime("%m-%d")
        for debut, fin, cibles, taux_operation, part in OPERATIONS:
            concerne = vendu & np.isin(categories[a], cibles) & jour_mois.between(debut, fin).to_numpy()
            taux = np.where(concerne & (rng.random(len(v)) < part), taux_operation, taux)
        v["remise_ttc"] = (v["prix_unitaire_ttc"] * v["quantite"] * taux + 1e-9).round(2)
        v["ean"], v["libelle_caisse"] = eans[a], libelles[a]

        v = v.sort_values(["jour", "code_magasin", "date_heure", "num_ticket"], kind="stable", ignore_index=True)
        v["num_ligne"] = v.groupby("num_ticket").cumcount() + 1
        if mois == JOUR_EN_DOUBLE[0]:  # export envoyé deux fois
            v = pd.concat([v, v[v["num_ticket"].str.startswith(JOUR_EN_DOUBLE[1])]], ignore_index=True)
        nouveau = mois >= MAJ_CAISSE
        colonnes = ["num_ticket", "num_ligne", "date_heure", "code_magasin", *(["canal"] if nouveau else []), "ean",
                    "libelle_caisse", "quantite", "prix_unitaire_ttc", "remise_ttc", "mode_paiement"]
        v[colonnes].to_csv(
            sortie / f"ventes_{mois.replace('-', '_')}.csv", sep=";", index=False, encoding="utf-8", decimal=",",
            float_format="%.2f", lineterminator="\n", date_format="%Y-%m-%d %H:%M:%S" if nouveau else "%d/%m/%Y %H:%M:%S")
        nb_total += len(v)
    return nb_total


def ecrire_classeur(chemin: Path, feuilles: dict[str, list[list]]) -> None:
    """Écrit un classeur Excel : une liste de lignes par onglet, dates au format AAAA-MM-JJ."""
    classeur = Workbook()
    classeur.remove(classeur.active)
    for nom, lignes in feuilles.items():
        feuille = classeur.create_sheet(nom)
        for ligne in lignes:
            feuille.append(ligne)
        for rangee in feuille.iter_rows():
            for cellule in rangee:
                if cellule.is_date:
                    cellule.number_format = "YYYY-MM-DD"
    classeur.save(chemin)


def en_date(valeur):
    return None if valeur is None else pd.Timestamp(valeur).to_pydatetime()


def generer_referentiels(parametres, sortie: Path) -> None:
    with open(sortie / "produits.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(parametres["produits"], f, ensure_ascii=False, indent=1)
    feuilles = {}
    for nom in ("magasins", "historique_regions"):
        lignes = parametres[nom]
        colonnes = list(lignes[0])
        feuilles[nom] = [colonnes] + [[en_date(l[c]) if c.startswith("date") else l[c] for c in colonnes] for l in lignes]
    ecrire_classeur(sortie / "magasins.xlsx", feuilles)
    o = parametres["objectifs"]
    ecrire_classeur(sortie / "objectifs_ca_ht_2026.xlsx", {"Objectifs 2026": [[o["titre"]], [None], o["entete"], *o["lignes"]]})


def generer_stocks(parametres, totaux, sortie: Path) -> int:
    articles = parametres["produits"]["articles"]
    libelles = {a["ean"]: a["libelle"] for a in articles}
    rang = {a["ean"]: i for i, a in enumerate(articles)}
    stocks = totaux[totaux["stock_fin_mois"].notna()]
    stocks = stocks.assign(rang=stocks["ean"].map(rang)).sort_values(["code_magasin", "mois", "rang"])
    for magasin, s in stocks.groupby("code_magasin"):
        entete = (["Date", "Code EAN", "Désignation", "Qté en stock"] if magasin == "LRO1"
                  else ["date_inventaire", "ean", "libelle", "stock_fin_mois"])
        dates = (pd.to_datetime(s["mois"]) + pd.offsets.MonthEnd(0)).dt.to_pydatetime()
        lignes = [[d, int(e) if magasin == "BIA1" else e, libelles[e], int(q)]
                  for d, e, q in zip(dates, s["ean"], s["stock_fin_mois"])]
        ecrire_classeur(sortie / f"stock_{magasin}.xlsx", {"Stock": [entete, *lignes]})
    return len(stocks)


def main() -> None:
    analyse = argparse.ArgumentParser(description="Génère les fichiers sources du projet.")
    analyse.add_argument("--sortie", type=Path, default=DOSSIER.parent / "data" / "raw")
    analyse.add_argument("--graine", type=int, default=2026)
    analyse.add_argument("--ecraser", action="store_true", help="remplace les fichiers sources déjà présents")
    options = analyse.parse_args()

    dossiers = {nom: options.sortie / nom for nom in ("ventes_caisse", "stocks", "referentiels")}
    presents = [f for d in dossiers.values() if d.exists() for f in d.iterdir() if f.is_file()]
    if presents and not options.ecraser:
        raise SystemExit(f"{len(presents)} fichiers déjà présents dans {options.sortie} : rien n'a été modifié. "
                         "Ajouter --ecraser pour les remplacer, ou --sortie pour écrire ailleurs.")
    for dossier in dossiers.values():
        dossier.mkdir(parents=True, exist_ok=True)

    with open(DOSSIER / "parametres.json", encoding="utf-8") as f:
        parametres = json.load(f)
    totaux = pd.read_csv(DOSSIER / "totaux_mensuels.csv.gz", dtype={"ean": str})
    tickets_jour = pd.read_csv(DOSSIER / "tickets_par_jour.csv.gz")

    generer_referentiels(parametres, dossiers["referentiels"])
    print("Référentiels : 3 fichiers")
    print(f"Stocks : {generer_stocks(parametres, totaux, dossiers['stocks']):,} lignes")
    nb_ventes = generer_ventes(np.random.default_rng(options.graine), parametres, totaux, tickets_jour, dossiers["ventes_caisse"])
    print(f"Ventes : {nb_ventes:,} lignes")
    print(f"Fichiers écrits dans {options.sortie}")
    print("Données équivalentes à celles d'origine, pas identiques : les résultats varieront légèrement.")


if __name__ == "__main__":
    main()
