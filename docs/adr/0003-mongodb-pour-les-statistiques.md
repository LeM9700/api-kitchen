# ADR-003 : MongoDB pour les statistiques précalculées

- **Statut** : acceptée
- **Date de la décision** : juin 2026, au démarrage du projet (documentée a posteriori en décembre 2026)
- **Découle de** : [ADR-001](0001-schema-postgresql-par-tenant.md)

## Contexte

Le tableau de bord d'un restaurant affiche son chiffre d'affaires, son nombre de commandes et son panier moyen, par jour, par mois et en direct, ainsi que l'état de son stock. Le super-admin consulte aussi un tableau de bord en direct pour l'ensemble des restaurants.

Calculer ces chiffres à chaque affichage voudrait dire relancer des agrégations (`SUM`, `COUNT` sur les commandes d'une période) sur la base transactionnelle, à chaque chargement de page, y compris pendant le service. Sur un projet précédent (`vite-gourmand-api`), ce calcul à la volée multipliait les requêtes à mesure que les périodes consultées s'élargissaient.

Avec un schéma par restaurant (ADR-001), les statistiques transverses demandent en plus de parcourir tous les schémas.

## Options envisagées

| Option | Pour | Contre |
|---|---|---|
| Calculer à la volée dans PostgreSQL | Toujours à jour, rien à opérer en plus | Charge sur la base transactionnelle à chaque affichage, coût qui grandit avec l'historique |
| Précalculer dans une table PostgreSQL (vue matérialisée ou table d'agrégats) | Une seule base, transactions et sauvegardes communes | Les agrégats partagent les ressources de la base de production |
| **Précalculer dans MongoDB** | Documents libres par type de statistique, lecture d'un document par affichage, charge séparée de la base transactionnelle | **Retenue**, avec une base de plus à opérer |

La décision clé est la **précalculation**. Le choix de MongoDB plutôt qu'une table PostgreSQL tient aussi à la souplesse des documents pour des statistiques dont la forme évolue. Ce n'est pas la seule option valable : une table d'agrégats PostgreSQL aurait rempli le même rôle.

## Décision

Le worker arq calcule les statistiques à intervalles fixes et les écrit dans MongoDB, une collection par restaurant et par type. L'API ne fait que lire le dernier document calculé.

| Collection | Calcul | Lue par |
|---|---|---|
| `daily_stats_{slug}` | Chaque jour à 00:05 UTC, pour la veille | `GET /admin/stats/daily` (30 derniers jours) |
| `monthly_stats_{slug}` | Chaque jour à 00:30 UTC, à partir des statistiques journalières | `GET /admin/stats/monthly` (12 derniers mois) |
| `live_dashboard_{slug}` | Toutes les 5 minutes | Tableau de bord en direct, restaurant et super-admin |
| `stock_snapshots_{slug}` | Toutes les heures | `GET /admin/stats/stock` |

Les écritures sont des `upsert` : relancer un calcul ne crée pas de doublon.

MongoDB stocke aussi des journaux non critiques : les connexions (`login_events_{slug}`), les alertes de sécurité et les jobs en échec.

## Conséquences

**Positives**
- Un affichage du tableau de bord coûte une lecture de document, quelle que soit la profondeur d'historique.
- La base transactionnelle n'est plus sollicitée par les tableaux de bord pendant le service.
- Le calcul est rejouable pour une date donnée (`aggregate_daily_stats(ctx, slug, date)`).

**Négatives**
- Une base de plus à héberger, sauvegarder et surveiller.
- Les chiffres sont différés : la veille pour le journalier, jusqu'à 5 minutes pour le direct.
- Si un job ne tourne pas, rien ne casse visiblement : le tableau de bord reste simplement vide. C'est arrivé : jusqu'en décembre 2026, le calcul journalier était déclaré au worker mais jamais planifié, si bien que les statistiques journalières et mensuelles restaient vides. Il est désormais planifié et couvert par un test qui vérifie aussi l'ordre journalier puis mensuel (`tests/test_worker_daily_stats_schedule.py`).

## Quand revoir cette décision

- Si le coût ou la charge d'exploitation de MongoDB devient disproportionné par rapport à son usage : migrer les agrégats vers une table PostgreSQL dédiée, puisque la logique de précalcul reste identique.
- Si un restaurant demande des chiffres en temps réel strict : ajouter un calcul à la volée limité à la journée en cours, à côté des agrégats.
- Ajouter une alerte quand une collection de statistiques n'a pas été mise à jour depuis plus de 24 h, pour qu'un job silencieux ne passe plus inaperçu.
