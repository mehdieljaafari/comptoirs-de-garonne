# Comptoirs de Garonne – Projet décisionnel « Pilotage des ventes »

> **Jeu de données fictif**, généré pour un projet de portfolio. L'enseigne, les magasins, les produits, les marques et tous les chiffres sont inventés.

## 1. Contexte client

Comptoirs de Garonne est une enseigne régionale d'épiceries fines et de caves : 12 magasins en Gironde, à Biarritz et à La Rochelle, environ 400 références (vins, spiritueux, épicerie, crèmerie, coffrets cadeaux).

Aujourd'hui, la direction reçoit chaque mois des exports de caisse et des fichiers Excel envoyés par les magasins. Les chiffres sont consolidés à la main, avec des écarts d'un tableau à l'autre. Elle fait appel à vous pour construire **un datamart des ventes et un tableau de bord fiable**, rafraîchi chaque mois.

Informations transmises par le client lors du cadrage :

- Le magasin de **Talence** a ouvert le 13 septembre 2025.
- Le magasin de **Bordeaux Chartrons** a fermé pour travaux du 2 au 22 février 2026.
- Une **réorganisation commerciale** a pris effet le 1er juillet 2026 : Arcachon, Lège-Cap-Ferret, Biarritz et La Rochelle forment désormais la région « Littoral Atlantique ».
- Le **logiciel de caisse** a été mis à jour le 1er octobre 2026. Le click & collect est suivi depuis cette date.
- Les prix de vente ont été revalorisés au 1er janvier 2026 sur une partie de l'assortiment.

## 2. Sources de données

| Dossier / fichier | Contenu | Format |
|---|---|---|
| `ventes_caisse/ventes_AAAA_MM.csv` | Export mensuel des lignes de tickets de caisse, tous magasins, de janvier 2025 à novembre 2026 | CSV, séparateur `;`, décimales à virgule, UTF-8 |
| `referentiels/produits.json` | Référentiel articles (état au 1er décembre 2026) | JSON |
| `referentiels/magasins.xlsx` | Liste des magasins (onglet `magasins`) et historique des régions commerciales (onglet `historique_regions`) | Excel |
| `referentiels/objectifs_ca_ht_2026.xlsx` | Objectifs mensuels de chiffre d'affaires HT par magasin pour 2026 | Excel (format « budget ») |
| `stocks/stock_<magasin>.xlsx` | Stock de fin de mois par article, un fichier par magasin, rempli par chaque magasin | Excel |

### Dictionnaire de données (fourni par le client)

**Ventes de caisse**

| Colonne | Description |
|---|---|
| `num_ticket` | Identifiant du ticket (magasin-date-numéro) |
| `num_ligne` | Numéro de la ligne dans le ticket |
| `date_heure` | Date et heure du passage en caisse |
| `code_magasin` | Code du magasin |
| `canal` | `magasin` ou `click_collect` (depuis la mise à jour de la caisse) |
| `ean` | Code-barres de l'article. `0000000000000` = article saisi manuellement en caisse (« article divers ») |
| `libelle_caisse` | Libellé de l'article tel qu'affiché en caisse |
| `quantite` | Quantité vendue. Négative pour un retour |
| `prix_unitaire_ttc` | Prix unitaire TTC **avant** remise |
| `remise_ttc` | Montant total TTC de la remise sur la ligne |
| `mode_paiement` | Moyen de paiement du ticket (`Avoir` pour un retour remboursé en avoir) |

**Référentiel produits** : `code_article`, `ean`, `libelle`, `categorie`, `sous_categorie`, `marque`, `taux_tva` (en %), `prix_vente_ttc` (prix actuel), `prix_achat_ht` (coût d'achat de référence), `date_creation`, `actif`, `date_arret`.

**Stocks** : date d'inventaire (dernier jour du mois), EAN, désignation, quantité en stock en fin de mois.

### Règles de gestion validées avec le client

- **CA HT d'une ligne** = (prix_unitaire_ttc × quantite − remise_ttc) / (1 + taux_tva / 100).
- Les **articles divers** sont comptés dans le CA avec une TVA de 20 % par convention, et exclus des analyses par produit.
- **Marge brute** = CA HT − prix_achat_ht × quantite. Le référentiel ne garde pas l'historique des coûts : on utilise le coût actuel pour toute la période.
- Les **retours** viennent en déduction du CA et des quantités.
- **Panier moyen** = CA HT / nombre de tickets de vente (hors tickets de retour).
- La direction veut pouvoir analyser les régions **selon l'organisation actuelle** (pour comparer N et N-1 sur un même périmètre) **et selon l'organisation en vigueur au moment de la vente**.

## 3. Besoins de la direction

1. **Suivi de l'activité** : CA HT, marge brute et taux de marge, nombre de tickets, panier moyen, par magasin, région, catégorie et mois.
2. **Comparaison N / N-1** : évolution par rapport à l'année précédente, globale et **à périmètre constant** (hors ouvertures et fermetures de magasins).
3. **Objectifs 2026** : taux d'atteinte des objectifs par magasin et par mois.
4. **Produits** : top et flop des références et des catégories, effet des opérations commerciales (soldes de janvier, foire aux vins de septembre).
5. **Stocks** : couverture de stock en jours de vente, ruptures (stock à zéro), surstocks.
6. **Click & collect** : poids du canal depuis octobre 2026.

## 4. Livrables attendus

1. **Des scripts ETL rejouables** (SQL, Python ou un outil ETL comme Talend) qui chargent toutes les sources, les nettoient et alimentent le datamart.
2. **Un modèle en étoile documenté** : au moins une table de faits Ventes, une table de faits Stocks, et les dimensions Date, Produit, Magasin (avec l'historique des régions).
3. **Un journal des contrôles qualité** : les problèmes de données rencontrés, leur volume et la règle appliquée pour chacun.
4. **Un tableau de bord Power BI** de 3 à 4 pages pour la direction.
5. **Une note de synthèse d'une page** avec les principaux enseignements et vos recommandations.

## 5. Proposition de plan pour une journée

| Étape | Durée indicative |
|---|---|
| Explorer les fichiers, repérer les formats et les incohérences | 1 h |
| Charger les données brutes (PostgreSQL ou BigQuery) | 1 h |
| Nettoyer et construire le modèle en étoile | 2 h 30 |
| Construire les mesures DAX et le tableau de bord | 2 h 30 |
| Rédiger le journal qualité, la note de synthèse et le README GitHub | 1 h |
