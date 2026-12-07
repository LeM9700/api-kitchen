# ADR-004 : un worker arq séparé de l'API

- **Statut** : acceptée
- **Date de la décision** : juin 2026 (documentée a posteriori en décembre 2026)

## Contexte

Une partie du travail ne doit pas se faire pendant une requête HTTP :

- **ce qui est lent ou dépend d'un tiers** : emails, SMS, notifications push, synchronisation du catalogue avec la caisse ;
- **ce qui doit se produire sans requête** : annuler les commandes restées en attente, expirer les points de fidélité, purger les positions des livreurs, calculer les statistiques, vérifier les alertes HACCP, les heures supplémentaires et le coût de main-d'œuvre.

Faire ce travail dans l'API rallongerait les temps de réponse, ferait échouer une commande si le fournisseur d'emails est lent, et obligerait à déclencher les tâches planifiées depuis l'extérieur.

## Options envisagées

| Option | Pour | Contre |
|---|---|---|
| Tâches de fond FastAPI (`BackgroundTasks`) | Rien à ajouter | Perdues si l'instance redémarre, pas de relance, pas de planification |
| Celery | Standard, très complet | Synchrone par défaut alors que tout le code est `async`, configuration plus lourde |
| **arq** (Redis) | Asynchrone comme FastAPI, léger, planification cron intégrée, relances | **Retenue** : moins d'écosystème que Celery |

## Décision

Un worker arq tourne dans un **processus et un service Railway distincts** de l'API (`python -m arq worker.main.WorkerSettings`), avec Redis comme file d'attente.

- L'API dépose des jobs (`enqueue_job`) et répond immédiatement.
- Le worker exécute aussi **une quinzaine de tâches planifiées** : chaque minute pour les commandes en attente, toutes les 5 ou 15 minutes pour le direct et les alertes, chaque heure pour le stock et la synchronisation du catalogue, chaque nuit pour les statistiques, la fidélité et les purges.
- **Relances** : 3 tentatives maximum par job, 120 s de délai par défaut, avec des délais plus longs pour les tâches lourdes.
- **Dead letter** : après la dernière tentative, le job en échec est enregistré dans MongoDB (`failed_jobs_{slug}`) pour être analysé et rejoué.
- Les tâches sont écrites pour supporter une relance. Par exemple, une alerte de stock est marquée envoyée *avant* l'envoi, pour éviter un doublon si le job est relancé.

## Conséquences

**Positives**
- Les requêtes restent rapides : un fournisseur d'emails lent ne bloque plus une commande.
- Un job qui échoue est relancé, puis tracé s'il échoue définitivement, au lieu d'être perdu.
- L'API et le worker se dimensionnent et redémarrent indépendamment.

**Négatives**
- Deux services à déployer, et Redis devient indispensable.
- **Un job planifié qui ne tourne pas ne fait aucun bruit.** C'est arrivé avec le calcul des statistiques journalières, déclaré mais jamais planifié (voir l'[ADR-003](0003-mongodb-pour-les-statistiques.md)).
- Les tâches doivent rester idempotentes, ce qui demande une discipline à chaque nouvelle tâche.

## Quand revoir cette décision

- Ajouter une supervision des tâches planifiées : heure de dernière exécution réussie par tâche, avec une alerte au-delà d'un seuil.
- Si le volume de jobs exige des priorités, des files multiples ou un routage complexe, réévaluer Celery ou un service de files managé.
