# ADR-002 : le `search_path` réappliqué à chaque transaction

- **Statut** : acceptée
- **Date de la décision** : 7 septembre 2026, commit `27f44a2` (documentée a posteriori en décembre 2026)
- **Découle de** : [ADR-001](0001-schema-postgresql-par-tenant.md)

## Contexte

Avec un schéma par restaurant (ADR-001), chaque session SQL doit pointer vers le bon schéma via `search_path` avant toute requête. Les sessions partagent un pool de connexions SQLAlchemy et asyncpg.

Lors d'une passe d'audit de l'isolation multi-tenant, le 7 septembre 2026, deux comportements de PostgreSQL et de SQLAlchemy, vérifiés sur une vraie base, ont montré qu'un restaurant pouvait lire les données d'un autre :

1. **Un `SET search_path` persiste sur la connexion physique après le `COMMIT`.** Le pool ne fait qu'un `ROLLBACK` quand la connexion lui revient, et ce `ROLLBACK` ne revient qu'à la valeur d'avant la transaction, qui peut elle-même être un reste d'un autre restaurant. Une connexion utilisée par le restaurant A pouvait donc servir la requête suivante du restaurant B, ou une session `public`, avec le schéma de A.
2. **Une session ORM ne garde pas la même transaction toute sa vie.** `AsyncSession.commit()` rend la connexion au pool, et la requête suivante sur la même session en emprunte une autre. Or plusieurs services font un `commit()` puis continuent d'utiliser la session, par exemple `favorites/router.py::add_favorite`.

## Options envisagées

| Option | Pourquoi elle ne suffit pas |
|---|---|
| `SET search_path` une fois à l'ouverture de la session | La valeur fuit vers l'utilisateur suivant de la connexion (constat 1) |
| `SET LOCAL search_path` une fois à l'ouverture | Disparaît au premier `commit()` : la suite de la session part sans schéma (constat 2). Une première version du correctif a échoué sur ce point |
| Préfixer chaque table par son schéma dans le code | Change chaque requête du dépôt, et un seul oubli suffit à fuiter |
| **Deux mécanismes complémentaires** (ci-dessous) | **Retenue** |

## Décision

1. **Mécanisme principal.** Un écouteur `SessionEvents.after_begin` réapplique le `search_path` voulu, stocké dans `session.info`, au début de **chaque** transaction de la session, pas seulement de la première. Un `commit()` intermédiaire suivi d'autres requêtes reste donc sûr.
2. **Filet de sécurité.** Un écouteur `PoolEvents.reset` remet `search_path = public` à **chaque** retour d'une connexion au pool, que ce soit après un commit, un rollback ou une exception. Une connexion utilisée hors des helpers prévus repart toujours d'un état neutre et connu.
3. `get_public_session()` cible désormais explicitement `public`, au lieu d'hériter de ce que la connexion contenait.

Le code et l'explication complète sont dans `app/core/database/session.py`.

## Preuve

`tests/test_search_path_pool_safety.py` contient 15 tests, exécutés sur un vrai PostgreSQL, qui reproduisent chaque scénario de fuite :

- restaurant A, commit, réutilisation de la connexion, puis restaurant B ;
- restaurant A, exception et rollback, puis restaurant B ;
- restaurant A, puis une session `public` sur la même connexion ;
- alternance A, B, A ;
- un commit interne suivi d'autres requêtes dans la même session ;
- des requêtes concurrentes (`asyncio.gather`) sur plusieurs restaurants, qui ne se contaminent jamais.

Plusieurs tests forcent une **connexion physique unique**, pour garantir que la réutilisation a vraiment lieu et que le test n'est pas vert par chance.

## Conséquences

**Positives**
- L'isolation ne dépend plus de l'historique d'une connexion, ni de la manière dont l'usage précédent s'est terminé.
- Les services peuvent faire des `commit()` intermédiaires sans précaution particulière.
- Le scénario est verrouillé par des tests : une régression casse la CI.

**Négatives**
- Une instruction `SET` de plus au début de chaque transaction. Le coût est négligeable face à une requête réseau, mais il existe.
- Le mécanisme repose sur des événements SQLAlchemy, moins visibles qu'un appel explicite. D'où le long commentaire en tête de `session.py` : à lire avant de toucher au `search_path`.

## Quand revoir cette décision

- En cas de passage à PgBouncer en mode *transaction pooling*, qui réattribue les connexions entre les transactions : vérifier que le `SET` en début de transaction reste suffisant, et rejouer les 15 tests derrière PgBouncer.
- En cas de changement de version majeure de SQLAlchemy ou d'asyncpg : rejouer les tests, puisque le correctif dépend de leur comportement.
