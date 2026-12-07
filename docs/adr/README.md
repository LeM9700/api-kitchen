# Décisions d'architecture (ADR)

Chaque fiche explique une décision structurante : le contexte, les options envisagées, le choix retenu, ce qu'il coûte et quand le revoir. Les décisions prises avant décembre 2026 ont été documentées a posteriori, à partir du code et de l'historique Git.

| N° | Décision | Statut |
|---|---|---|
| [001](0001-schema-postgresql-par-tenant.md) | Un schéma PostgreSQL par restaurant | Acceptée |
| [002](0002-search-path-reapplique-a-chaque-transaction.md) | Le `search_path` réappliqué à chaque transaction | Acceptée |
| [003](0003-mongodb-pour-les-statistiques.md) | MongoDB pour les statistiques précalculées | Acceptée |
| [004](0004-worker-arq-separe.md) | Un worker arq séparé de l'API | Acceptée |
| [005](0005-migrations-sans-destruction.md) | Des migrations qui ne détruisent pas de données | Acceptée |
| [006](0006-chiffrement-fail-closed-des-secrets.md) | Chiffrement des secrets en base, une clé par usage, sans repli en clair | Acceptée |
| [007](0007-refresh-tokens-en-base-revocables.md) | Des refresh tokens stockés en base, révocables et à usage unique | Acceptée |
| [008](0008-probes-liveness-et-readiness.md) | Deux sondes de santé, vivant et prêt | Acceptée |

## Ajouter une décision

1. Copier une fiche existante sous le numéro suivant : `0009-titre-court.md`.
2. Remplir contexte, options, décision, conséquences et « quand revoir ».
3. L'ajouter à ce tableau, dans la même PR que le code qu'elle concerne.

Une décision remplacée n'est pas supprimée : son statut passe à « Remplacée par ADR-XXX ».
