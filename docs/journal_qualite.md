# Journal des contrôles qualité

Problèmes rencontrés dans les fichiers sources, leur volume et la règle appliquée. Données de janvier 2025 à novembre 2026. Les fichiers bruts ne sont jamais modifiés : chaque règle est appliquée par les scripts de `etl/` et `sql/`.

Les volumes sont ceux des fichiers d'origine. Avec les fichiers produits par `simulation/generer_sources.py`, les mêmes anomalies sont présentes, mais certains volumes diffèrent légèrement.

## Résumé

| Source | Lignes reçues | Lignes supprimées | Lignes chargées |
|---|---|---|---|
| Ventes de caisse (23 fichiers) | 930 757 | 209 | 930 548 |
| Stocks (12 fichiers) | 100 523 | 0 | 100 523 |

## Problèmes corrigés

| N° | Source | Problème | Volume | Règle appliquée | Script |
|---|---|---|---|---|---|
| 1 | Ventes | Lignes en double exact, à Mérignac le 14/03/2026 | 209 lignes, 96 tickets | Une seule copie conservée | `nettoyage_ventes.py` |
| 2 | Ventes | Deux formats de date : `JJ/MM/AAAA` jusqu'en septembre 2026, `AAAA-MM-JJ` ensuite | 848 474 et 82 283 lignes | Format unique `AAAA-MM-JJ HH:MM:SS` | `nettoyage_ventes.py` |
| 3 | Ventes | Colonne `canal` absente avant la mise à jour de la caisse du 01/10/2026 | 21 fichiers sur 23 | Colonne ajoutée avec la valeur `magasin` | `nettoyage_ventes.py` |
| 4 | Ventes | Montants avec une virgule décimale | 23 fichiers | Convertis en nombres | `nettoyage_ventes.py` |
| 5 | Stocks | Intitulés de colonnes différents à La Rochelle (`Date`, `Code EAN`, `Désignation`, `Qté en stock`) | 1 fichier, 8 628 lignes | Intitulés harmonisés. Un intitulé inconnu arrête le script | `nettoyage_stocks.py` |
| 6 | Stocks | Codes EAN enregistrés comme des nombres à Biarritz | 1 fichier, 8 628 lignes | Convertis en texte sur 13 chiffres | `nettoyage_stocks.py` |
| 7 | Objectifs | Tableau de budget : titre sur deux lignes, un mois par colonne | 12 magasins × 12 mois | Une ligne par magasin et par mois | `chargement_dwh.py` |

## Particularités conservées et signalées

| N° | Source | Constat | Volume | Règle appliquée |
|---|---|---|---|---|
| 8 | Ventes | Articles saisis à la main (`ARTICLE DIVERS`, EAN `0000000000000`) | 1 836 lignes, 26 742 € HT | Comptés dans le CA avec 20 % de TVA, exclus de la marge et des analyses par produit |
| 9 | Ventes | Heures regroupées à 19:25, sans aucune vente au-delà | 29 528 lignes (3,2 %) | Colonne `heure_plafonnee`. Ne pas analyser les ventes par heure sans les exclure |
| 10 | Ventes | Tickets dont l'heure précède celle d'un ticket de numéro inférieur, le même jour et dans le même magasin | 23 693 tickets sur 433 896 (5,5 %) | Aucune correction. Ne pas classer les tickets par numéro pour suivre la journée |
| 11 | Ventes | Aucune vente à Bordeaux Chartrons du 02/02 au 22/02/2026 | 21 jours | Fermeture pour travaux confirmée par le client. Février exclu du périmètre constant, les deux années |
| 12 | Ventes | Retours | 1 081 tickets | Déduits du CA et des quantités, exclus du nombre de tickets et du panier moyen |
| 13 | Stocks | Inventaires d'articles déjà retirés de la vente | 153 lignes, dont 10 à zéro | Exclus du taux de rupture |
| 14 | Stocks | Articles à zéro en fin de mois dont les ventes ne baissent pas ensuite | 3 133 lignes à zéro, hors articles arrêtés | Conservés. Recomptage recommandé au client |
| 15 | Produits | Un seul coût d'achat par article, sans historique | 395 articles | Coût actuel appliqué à toute la période, selon la règle du client. La hausse du taux de marge n'est pas prouvée |
| 16 | Magasins | Quatre magasins changent de région le 01/07/2026 | Arcachon, Lège-Cap-Ferret, Biarritz, La Rochelle | Deux versions par magasin, pour analyser les deux organisations |
| 17 | Ventes | Doublons possibles : même magasin, même seconde, même article et même quantité | 66 lignes, soit 33 paires | Conservés, voir ci-dessous |

### Pourquoi les 66 doublons possibles sont conservés

- **31 paires se trouvent sur deux tickets différents.** Les tickets ne sont pas nominatifs : rien ne permet de savoir s'il s'agit d'un même achat enregistré deux fois ou de deux clients servis en même temps à deux caisses.
- **Les indices vont plutôt vers deux achats distincts.** Une seule paire correspond à deux tickets entièrement identiques, moyen de paiement compris. Pour les 30 autres, le reste du ticket diffère.
- **2 paires se trouvent dans un même ticket** et ne sont pas des doublons : ce sont des articles divers saisis à des prix différents.
- **L'enjeu est négligeable** : 519,54 € TTC sur toute la période si les 31 paires étaient de vrais doublons. Supprimer à tort de vraies ventes fausserait le CA sans pouvoir être détecté.

Le doute ne peut pas être levé avec les données actuelles. Un identifiant de caisse ou le compte client proposé dans la note de synthèse permettrait de trancher à l'avenir.

## Contrôles sans anomalie

**Ventes**
- Aucune valeur obligatoire vide, aucune date illisible, aucun EAN mal formé.
- Aucun couple ticket et ligne en double après la correction n° 1.
- Aucune quantité nulle, aucun prix négatif ou nul, aucune remise supérieure au montant de la ligne.
- Le magasin et la date inscrits dans le numéro de ticket correspondent toujours à ceux de la ligne.
- Tous les EAN, hors articles divers, existent dans le référentiel, avec le même libellé.
- Aucune vente avant la création d'un article ni après son arrêt.

**Stocks**
- Aucune valeur vide, aucun stock négatif, aucun inventaire en double.
- Toutes les dates tombent un dernier jour de mois.

## Contrôles à chaque chargement

`etl/chargement_dwh.py` annule tout le chargement si un de ces contrôles échoue :
- même nombre de lignes dans les sources et dans le datamart ;
- CA HT et marge brute égaux, à 0,50 € près, à un calcul indépendant fait en Python ;
- périodes de région sans trou ni chevauchement, et une seule version actuelle par magasin ;
- marge calculée pour toutes les ventes, hors articles divers ;
- aucun ticket mêlant ventes et retours.

## Contrôle du tableau de bord

Le 18/12/2026, les valeurs des 29 visuels de données ont été recalculées depuis les fichiers bruts, sous neuf combinaisons de filtres : 4 555 valeurs, aucun écart de plus d'un centime. Le 19/12/2026, la formule de la hausse des ventes à atteindre pour compenser une remise a été corrigée : ce contrôle reprenait la même formule et n'avait donc pas vu l'erreur.
