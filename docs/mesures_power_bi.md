# Tableau de bord et mesures Power BI

Les 85 mesures sont dans la table `Mesures` du modèle `powerbi/cdg_pbip.pbip`, rangées en sept dossiers. Elles suivent les règles de gestion du cahier des charges.

## Règles d'utilisation

- **Choisir une année.** Les comparaisons restent vides si la période choisie n'a pas d'année précédente dans les données, par exemple en 2025 ou sans filtre. Les pages s'ouvrent sur 2026.
- **Année précédente.** Toujours les mêmes mois, un an plus tôt. Les sous-titres des visuels l'écrivent en toutes lettres, par exemple « par rapport à janvier-novembre 2025 », et suivent les filtres.
- **Année en cours.** La comparaison et l'objectif à date s'arrêtent au dernier jour de vente chargé. Décembre 2026 n'est donc pas compté tant qu'il n'est pas vendu.
- **Après une modification du modèle**, cliquer sur « Actualiser » : les pages restent vides tant que les données ne sont pas rechargées.
- **Régions.** Utiliser `region_actuelle` pour comparer deux années, et `region_historique` pour l'organisation en vigueur au moment de la vente.
- **Magasins.** Utiliser `nom_magasin` ou `code_magasin`, jamais `magasin_key`.
- **Objectifs.** Ils sont mensuels et par magasin : pas d'axe par jour ni par produit.
- **Stocks.** Passer par les mesures. Additionner la colonne `stock_fin_mois` sur plusieurs mois n'a pas de sens.

## Pages

| Page | Question | Besoins couverts |
|---|---|---|
| Synthèse | Comment va l'activité ? | CA HT, marge, panier moyen, comparaison avec l'année précédente, objectifs, régions et catégories |
| Magasins et objectifs | Quels magasins ont besoin d'aide ? | Taux d'atteinte par magasin et par mois, écart en euros, fréquentation |
| Produits et opérations | Que vendre, et les remises sont-elles utiles ? | Top et flop des références, plus fortes variations sur un an, effet des opérations |
| Stocks et click & collect | Quels stocks vérifier, et que pèse le click & collect ? | Couverture, ruptures, surstocks, poids du canal |

- Les filtres Année, Mois et Région actuelle sont communs aux quatre pages.
- **Organisation des régions** (page Synthèse) bascule le graphique entre l'organisation actuelle et celle en vigueur au moment de la vente. C'est un paramètre de champ, dans la table du même nom.
- Le tableau des opérations montre toujours toutes les années : il ne suit pas les filtres Année et Mois.

## Limites à afficher près des visuels

- **Marge** : le coût d'achat actuel est appliqué aux deux années. `Écart de coût année précédente annulant la hausse de marge` donne l'écart de coût (3,3 % sur janvier-novembre 2026) qui suffirait à effacer la hausse.
- **Ruptures** : les ventes ne baissent pas après un stock relevé à zéro. `CA HT exposé par jour` sert à choisir quoi vérifier en premier, ce n'est pas une perte.
- **Effet des opérations** : la méthode a une marge d'erreur de −6,5 à +4,6 % sur les quantités. Un effet dans cette plage n'est pas significatif.
- **Click & collect** : suivi depuis le 01/10/2026 seulement.

## Vocabulaire

| Terme | Signification |
|---|---|
| Périmètre constant | Magasins comparables sur les deux années : sans Talence (ouvert en septembre 2025) ni Bordeaux Chartrons en février (travaux en 2026) |
| Jours de stock restants | Jours de vente possibles sans nouvelle livraison : stock du dernier inventaire divisé par les ventes moyennes par jour des 91 jours précédents. Mesure `Couverture (jours)` |
| Taux de rupture | Part des articles à stock zéro en fin de mois, hors articles retirés de la vente |
| Stock trop élevé | Plus de 180 jours de ventes en stock, ou du stock sans aucune vente sur 91 jours |
| CA HT habituel par jour | CA HT moyen par jour sur 12 mois, pour un article dans un magasin. Mesure `CA HT exposé par jour` |
| Hausse à atteindre | Quantités à vendre en plus pour que l'opération ne fasse pas perdre de marge. Tient compte de la part réelle des articles remisés (59 à 70 %) |
| Variation mesurée | Écart entre l'opération et les 28 jours suivants, comparé à celui des catégories sans remise |
| Remise compensée ? | Oui si la variation mesurée des quantités atteint la hausse à atteindre |
| Articles divers | Articles saisis à la main en caisse : comptés dans le CA HT, sans marge connue |

## Liste des mesures

### 1. Activité

| Mesure | Définition |
|---|---|
| `CA HT` | Chiffre d'affaires HT, net des remises et des retours. Articles divers compris. |
| `CA HT hors articles divers` | CA HT des articles du référentiel. Base du taux de marge et des analyses par produit. |
| `Marge brute` | CA HT moins coût d'achat actuel. Hors articles divers, sans coût connu. |
| `Taux de marge` | Marge brute / CA HT hors articles divers. Coût d'achat actuel appliqué à toute la période : une hausse ne prouve pas une meilleure rentabilité. |
| `Quantité vendue` | Unités vendues, retours déduits. Articles divers compris. |
| `Tickets de vente` | Nombre de tickets distincts, hors tickets de retour. |
| `Panier moyen HT` | CA HT / tickets de vente. Par catégorie ou produit : montant de cette catégorie dans les tickets qui la contiennent. |
| `Jours d'ouverture` | Nombre de jours avec au moins une vente, additionnés sur les magasins. Ignore le filtre produit. |
| `Tickets par jour d'ouverture` | Fréquentation moyenne d'un magasin par jour ouvert. |
| `CA HT par m²` | CA HT / surface de vente des magasins ouverts sur la période. Comparer les magasins sur une même période, 12 mois de préférence. |
| `Part du CA par magasin` | Part dans le CA HT de tous les magasins, pour la même période et les mêmes produits. |
| `Part du CA par produit` | Part dans le CA HT de tous les produits, pour la même période et les mêmes magasins. |
| `Dernière date de vente` | Dernier jour de vente chargé, quel que soit le filtre. À afficher dans l'en-tête des pages. |

### 2. Comparaison avec l'année précédente

| Mesure | Définition |
|---|---|
| `CA HT année précédente` | CA HT des mêmes jours l'année précédente, arrêté au dernier jour vendu. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution CA HT` | Évolution du CA HT par rapport à l'année précédente, ouvertures et fermetures comprises. |
| `CA HT périmètre constant` | CA HT sans Talence (ouvert en septembre 2025) ni Bordeaux Chartrons en février (travaux en 2026). |
| `CA HT année précédente périmètre constant` | CA HT à périmètre constant des mêmes jours l'année précédente. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution CA HT périmètre constant` | Évolution comparable du CA HT, hors ouvertures et fermetures. À privilégier pour juger la croissance. |
| `Écart CA HT périmètre constant` | Gain ou perte de CA HT en euros par rapport à l'année précédente. Par produit : montre le poids des arrêts de références. |
| `Marge brute année précédente` | Marge brute des mêmes jours l'année précédente. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution marge brute` | Évolution de la marge brute par rapport à l'année précédente, au coût d'achat actuel. |
| `Taux de marge année précédente` | Taux de marge des mêmes jours l'année précédente. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution taux de marge (points)` | Écart de taux de marge avec l'année précédente, en points. Surestimé si les coûts d'achat ont augmenté. |
| `Tickets de vente année précédente` | Tickets de vente des mêmes jours l'année précédente. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution tickets de vente` | Évolution de la fréquentation par rapport à l'année précédente. |
| `Panier moyen HT année précédente` | Panier moyen des mêmes jours l'année précédente. Vide si la période choisie n'a pas d'année précédente dans les données (2025). |
| `Évolution panier moyen` | Évolution du panier moyen HT par rapport à l'année précédente. |
| `Évolution quantités périmètre constant` | Effet volume : évolution des unités vendues, hors retours et articles divers. |
| `Effet prix` | Hausse des prix avant remise, aux quantités vendues de la période. Périmètre constant, références vendues les deux années. |
| `Écart de coût année précédente annulant la hausse de marge` | De combien les coûts d'achat de l'année précédente devaient être inférieurs aux coûts actuels pour que la hausse du taux de marge disparaisse. |

### 3. Objectifs

| Mesure | Définition |
|---|---|
| `Objectif CA HT` | Objectif de CA HT de la période, mois à venir compris. Pas de sens par produit ni par jour : vide si un produit est filtré. |
| `Objectif CA HT à date` | Objectif des seuls mois déjà vendus. À comparer au réalisé. |
| `CA HT des mois avec objectif` | Réalisé des mois qui ont un objectif (2026). Évite de comparer les ventes de 2025 aux objectifs de 2026. |
| `Taux d'atteinte` | Réalisé / objectif à date, au mois ou au-delà. |
| `Écart à l'objectif` | Réalisé moins objectif à date, en euros HT. |
| `Magasins à l'objectif` | Nombre de magasins qui atteignent leur objectif sur la période choisie. |
| `Mois à l'objectif` | Nombre de mois vendus où l'objectif est atteint. |
| `Tickets manquants par jour d'ouverture` | Tickets supplémentaires par jour ouvert pour atteindre l'objectif, au panier moyen actuel. Vide si l'objectif est atteint. |

### 4. Produits et opérations

| Mesure | Définition |
|---|---|
| `Rang produit` | Rang du produit par CA HT, parmi les produits affichés. Hors articles divers. |
| `CA HT références comparables` | CA HT des références actives et créées avant le début de la période. À utiliser pour le flop : écarte les nouveautés et les articles arrêtés. |
| `Part du CA des 10 premières références` | Concentration du CA sur les 10 meilleures références de la période. |
| `Part cumulée du CA` | Part du CA HT faite par ce produit et tous les mieux classés (courbe de Pareto). |
| `Remises HT` | Montant HT de toutes les remises accordées. |
| `Remises HT des opérations` | Coût HT des soldes de janvier (20 %) et de la foire aux vins (15 %). |
| `Remises HT permanentes` | Coût HT de la remise de 10 % accordée toute l'année. |
| `Effet opération quantités` | Effet de l'opération sur les quantités des catégories remisées, par rapport aux autres catégories et aux 28 jours suivants. Afficher par opération et par année. |
| `Effet opération CA HT` | Effet de l'opération sur le CA HT des catégories remisées, par rapport aux autres catégories et aux 28 jours suivants. Afficher par opération et par année. |
| `Effet opération marge brute` | Effet de l'opération sur la marge brute des catégories remisées, par rapport aux autres catégories et aux 28 jours suivants. Afficher par opération et par année. |
| `Volume nécessaire pour compenser la remise` | Hausse des quantités à atteindre pour que l'opération ne fasse pas perdre de marge = remises de l'opération / marge restante des catégories remisées. Afficher par opération et par année. |
| `Remise compensée` | Oui si la variation mesurée des quantités atteint la hausse à atteindre. |
| `Rang flop produit` | Rang du produit en partant du plus faible CA HT, parmi les références comparables. |
| `Rang écart produit` | Rang du produit par écart de CA HT avec l'année précédente à périmètre constant, hausse ou baisse. |

### 5. Stocks

| Mesure | Définition |
|---|---|
| `Dernier inventaire` | Date du dernier inventaire de la période choisie. Toutes les mesures « fin de période » s'y réfèrent. |
| `Stock fin de période` | Unités en stock au dernier inventaire de la période. Ne s'additionne pas d'un mois à l'autre. |
| `Valeur du stock HT` | Stock du dernier inventaire de la période, au coût d'achat actuel. |
| `Ventes par jour (91 jours)` | Unités vendues par jour sur les 91 jours qui précèdent le dernier inventaire, retours déduits. Ne compte que les jours où le magasin existait et n'était pas fermé pour travaux. |
| `Couverture (jours)` | Nombre de jours de ventes en stock, au rythme des 91 derniers jours. |
| `Ruptures fin de période` | Références à stock zéro au dernier inventaire, par magasin. Hors articles arrêtés. |
| `Taux de rupture` | Part des références à stock zéro, en moyenne sur les inventaires de la période. Hors articles arrêtés. |
| `CA HT exposé par jour` | CA HT quotidien habituel (12 mois) des références en rupture au dernier inventaire. Sert à prioriser les vérifications : les ventes ne baissent pas après une rupture relevée. |
| `Références en surstock` | Couples magasin et référence avec plus de 180 jours de ventes en stock, ou du stock sans aucune vente sur 91 jours. |
| `Valeur des surstocks HT` | Valeur au coût d'achat des références en surstock. À lire avec la saison : l'été écoule presque tout. |
| `Part du stock en surstock` | Valeur des surstocks / valeur totale du stock. |

### 6. Click & collect

| Mesure | Définition |
|---|---|
| `CA HT click & collect` | CA HT du click & collect, suivi depuis le 01/10/2026. |
| `Part du click & collect` | Part du CA HT faite en click & collect, calculée seulement depuis le 01/10/2026, date de début du suivi. |
| `Part des tickets click & collect` | Part des tickets de vente en click & collect depuis le 01/10/2026. |
| `Panier moyen click & collect HT` | CA HT des tickets de vente en click & collect / nombre de ces tickets, hors retours. |
| `Panier moyen en magasin HT` | Même calcul pour les ventes en magasin, depuis le 01/10/2026 pour comparer sur la même période. |

### 7. Mise en forme

| Mesure | Définition |
|---|---|
| `Texte période comparée` | Période de comparaison en toutes lettres, par exemple « janvier-novembre 2025 ». S'arrête au dernier mois vendu. |
| `Texte CA HT` | Sous-titre de la carte CA HT. |
| `Texte taux de marge` | Sous-titre de la carte taux de marge. |
| `Texte panier moyen` | Sous-titre de la carte panier moyen. |
| `Texte évolution` | Sous-titre des graphiques d'évolution. |
| `Texte comparaison` | Sous-titre de la carte d'évolution. |
| `Texte évolution détaillé` | Sous-titre du graphique d'évolution, avec la définition du périmètre constant. |
| `Texte activité` | Sous-titre du tableau d'activité des magasins. |
| `Texte courbe` | Sous-titre de la courbe mensuelle. |
| `Texte objectif` | Sous-titre de la carte taux d'atteinte. |
| `Texte click & collect` | Sous-titre de la carte click & collect. |
| `Texte inventaire` | Sous-titre des visuels de stock. |
| `Texte dernière vente` | Date de fraîcheur des données, pour l'en-tête des pages. |
| `Couleur écart objectif` | Rouge si négatif, bleu sinon. |
| `Couleur évolution` | Rouge si négatif, bleu sinon. |
| `Couleur écart produit` | Rouge si négatif, bleu sinon. |
| `Couleur atteinte` | Fond de la matrice des objectifs : rouge sous 95 %, gris entre 95 et 105 %, bleu au-dessus. |
