# ADR-008 : deux sondes de santé, vivant et prêt

- **Statut** : acceptée
- **Date de la décision** : juin 2026, au démarrage du projet (documentée a posteriori en décembre 2026)

## Contexte

L'API tourne sur Railway et dépend de PostgreSQL et de Redis. Deux questions différentes se posent :

- **le processus est-il vivant ?** S'il est bloqué, il faut le redémarrer ;
- **peut-il servir des requêtes ?** Si la base est injoignable, redémarrer le processus ne servira à rien, et lui envoyer du trafic produira seulement des erreurs.

Une seule sonde qui teste aussi la base confondrait les deux : une panne de PostgreSQL ferait redémarrer en boucle des instances saines.

## Décision

- **`GET /health`** (vivant) : répond toujours si le processus tourne, sans dépendance externe. Renvoie la version, l'environnement et la durée depuis le démarrage.
- **`GET /health/ready`** (prêt) : exécute `SELECT 1` sur PostgreSQL et `PING` sur Redis. Répond `503` si l'un des deux échoue.
- MongoDB n'est pas vérifié : les statistiques et les journaux qu'il stocke ne sont pas nécessaires pour prendre une commande (voir l'[ADR-003](0003-mongodb-pour-les-statistiques.md)).
- Les deux routes sont masquées de la documentation en production.
- Le `RUNBOOK.md` impose de vérifier les deux sondes avant de clore un incident.

## Conséquences

**Positives**
- Une panne de base de données ne provoque pas de redémarrages en boucle.
- Le diagnostic est immédiat : un `503` sur `/health/ready` indique laquelle des deux dépendances est tombée.

**Négatives**
- Sur Railway, le contrôle de santé sert surtout pendant le déploiement : une nouvelle version ne remplace l'ancienne qu'une fois saine. Il ne retire pas une instance du trafic en continu, comme le ferait Kubernetes.
- Le contrôle de santé doit être configuré dans les réglages du service Railway : rien dans `railpack.json` ne le déclare aujourd'hui.

## Quand revoir cette décision

- Déclarer le chemin du contrôle de santé (`/health/ready`) dans la configuration versionnée du service, pour qu'il ne dépende pas d'un réglage manuel.
- Ajouter une surveillance externe qui interroge `/health/ready` toutes les minutes et alerte en cas d'échec, puisque Railway ne le fait pas en continu.
