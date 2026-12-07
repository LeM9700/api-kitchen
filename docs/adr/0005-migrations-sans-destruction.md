# ADR-005 : des migrations qui ne détruisent pas de données

- **Statut** : acceptée
- **Date de la décision** : octobre 2026, avec les fondations HACCP (documentée a posteriori en décembre 2026)
- **Lié à** : [ADR-001](0001-schema-postgresql-par-tenant.md)

## Contexte

Les migrations Alembic s'appliquent à chaque schéma de restaurant (ADR-001) et tournent automatiquement au démarrage de l'API sur Railway (`alembic upgrade head`, avant `uvicorn`).

Certaines données ont une valeur de preuve. Les relevés HACCP (températures, contrôles, non-conformités) peuvent être demandés lors d'un contrôle sanitaire, et les mouvements de stock servent aux comptes. Les supprimer en revenant à une version précédente du schéma serait une perte grave, et parfois une faute.

Les schémas des restaurants n'ont pas tous le même historique : un restaurant créé récemment est provisionné directement dans l'état final.

## Décision

1. **Les migrations sont additives.** On ajoute des tables et des colonnes. On ne supprime ni ne renomme rien dans la même version que le code qui l'utilise.
2. **Les migrations qui portent des données de preuve refusent le retour arrière destructif.** Leur `downgrade()` lève une erreur explicite au lieu de supprimer les tables (`haccp_p1_20261003_foundations`), ou ne fait volontairement rien quand l'annulation serait dangereuse (`0057_encrypt_tenant_mfa_secrets`, qui remettrait des secrets en clair).
3. **Le retour arrière se fait côté application** : on redéploie la version précédente du code, qui ignore les nouvelles tables, en laissant le schéma en place. Une restauration de sauvegarde, vérifiée et isolée, n'est utilisée qu'en dernier recours. La procédure est dans `RUNBOOK.md`.
4. **Les migrations sont idempotentes** quand elles touchent des schémas d'âges différents : elles vérifient l'existence d'une table ou d'une contrainte avant d'agir.
5. **`alembic check`** vérifie que les modèles ORM et les migrations correspondent (`alembic_check.sh`).

## Conséquences

**Positives**
- Un retour arrière de l'application ne peut pas effacer de relevés HACCP ni d'historique de stock.
- Un déploiement raté se corrige en redéployant l'ancien code, sans toucher aux données.
- Les migrations rejouées sur un schéma déjà à jour ne cassent rien.

**Négatives**
- Le schéma garde des colonnes et des tables devenues inutiles, à nettoyer plus tard dans des migrations dédiées.
- Revenir réellement à un ancien schéma demande une procédure manuelle, plus lente qu'un `alembic downgrade`.
- **Les migrations tournent au démarrage, à chaque déploiement.** Une migration fautive poussée sur `main` part directement en production. D'où l'obligation de passer par une PR avec CI verte avant tout merge (voir le README).

## Quand revoir cette décision

- Pour supprimer réellement une colonne : procéder en deux versions. D'abord le code cesse de l'utiliser, puis une migration la supprime, une fois la version précédente hors service.
- Si le nombre de restaurants rend les migrations au démarrage trop longues : les sortir dans une étape de déploiement dédiée, avant le démarrage des instances.
