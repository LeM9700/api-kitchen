# ADR-001 : un schéma PostgreSQL par restaurant

- **Statut** : acceptée
- **Date de la décision** : juin 2026, au démarrage du projet (documentée a posteriori en décembre 2026)

## Contexte

api-kitchen est une API unique partagée par plusieurs restaurants. Chaque restaurant y stocke des données sensibles : commandes, paiements, clients, fiches RH, relevés HACCP. Un restaurant ne doit jamais pouvoir lire ou modifier les données d'un autre, y compris à la suite d'un bug applicatif.

La contrainte économique est forte : le projet est porté par un développeur seul, avec un budget d'hébergement limité. L'objectif à un an est d'environ 100 restaurants.

## Options envisagées

| Option | Isolation | Coût d'exploitation | Raison du choix |
|---|---|---|---|
| **Une API et une base par restaurant** | Maximale | Une instance et une base par client : coût linéaire, déploiements multipliés | Écartée pour le coût |
| **Une base, une colonne `tenant_id` et du Row Level Security** | Bonne si chaque table est couverte. Un oubli de politique ou de filtre suffit à fuiter | Le plus bas | Pas évaluée au démarrage, comparée a posteriori : la sécurité repose sur la discipline table par table |
| **Une base, un schéma par restaurant** (`tenant_{slug}`) | Forte : les tables d'un restaurant sont physiquement séparées | Une seule instance PostgreSQL et une seule API | **Retenue** |

## Décision

Chaque restaurant a son propre schéma PostgreSQL, nommé `tenant_{slug}`. Le schéma `public` contient seulement les données communes à la plateforme, comme la table `tenants`.

- Le **provisioning** d'un restaurant crée son schéma puis ses tables dans une seule transaction (`app/core/tenancy/provisioning.py`). En cas d'échec, rien n'est créé à moitié.
- Les **migrations** Alembic bouclent sur tous les restaurants (`SELECT slug FROM public.tenants`) et appliquent le même changement à chaque schéma.
- Une requête ne touche les données d'un restaurant qu'après que la session a positionné son `search_path` sur le bon schéma. Le détail est dans l'[ADR-002](0002-search-path-reapplique-a-chaque-transaction.md).

## Conséquences

**Positives**
- Une requête sans filtre de restaurant ne peut pas lire les données d'un autre : l'isolation est portée par la base, pas seulement par le code.
- Supprimer ou exporter un restaurant revient à traiter un schéma entier, ce qui simplifie les demandes RGPD.
- Une seule instance à opérer, sauvegarder et surveiller.

**Négatives**
- Chaque migration est exécutée autant de fois qu'il y a de restaurants. Le temps de déploiement augmente avec leur nombre.
- Les requêtes transverses, comme les statistiques plateforme du super-admin, demandent un traitement à part : boucle sur les schémas ou agrégats précalculés (voir l'ADR-003 sur MongoDB).
- L'isolation dépend d'un `search_path` correct. Sur un pool de connexions, c'est un piège réel, traité dans l'ADR-002.
- Les migrations doivent rester rejouables et sûres sur des schémas d'âges différents.

## Quand revoir cette décision

- **Au-delà de quelques centaines de restaurants** : PostgreSQL gère des milliers de schémas, mais le temps de migration et le catalogue système deviennent à surveiller. Mesurer la durée de `alembic upgrade head` à chaque palier.
- **Si un client exige une isolation physique**, par exemple pour un contrat ou une certification : l'offrir en option payante, avec une base dédiée, sans changer le modèle pour les autres.
- Le choix « une base par restaurant », écarté pour le coût, reste valable à petite échelle. Ce n'était pas une erreur : à 100 restaurants, il aurait multiplié les coûts et la charge d'exploitation sans gain proportionnel.
