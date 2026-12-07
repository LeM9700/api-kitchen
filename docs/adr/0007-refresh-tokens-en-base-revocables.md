# ADR-007 : des refresh tokens stockés en base, révocables et à usage unique

- **Statut** : acceptée
- **Date de la décision** : juin 2026, renforcée en septembre 2026 (documentée a posteriori en décembre 2026)

## Contexte

L'API sert des applications mobiles et des back-offices utilisés toute la journée par le personnel des restaurants. Il faut des sessions longues pour ne pas redemander le mot de passe à chaque service, sans perdre la capacité de couper un accès : un employé qui quitte le restaurant, un téléphone volé, un compte compromis.

Un JWT seul ne peut pas être révoqué avant son expiration.

## Options envisagées

| Option | Pour | Contre |
|---|---|---|
| JWT d'accès longue durée seul | Aucun stockage | Impossible à révoquer : un jeton volé reste valide jusqu'à expiration |
| Sessions serveur classiques | Révocation simple | Une lecture en base à chaque requête |
| **Access token court + refresh token stocké en base** | Requêtes sans lecture en base, révocation possible au renouvellement | **Retenue** : une table et une logique de rotation à maintenir |

## Décision

- **Access token JWT de 15 minutes**, vérifié sans accès à la base.
- **Refresh token de 30 jours** pour les restaurants, **7 jours** pour les super-admins, dont le compte a un impact plus large en cas de compromission.
- Le refresh token est **stocké haché** (bcrypt), jamais en clair. Une **empreinte HMAC-SHA256** (`token_lookup`) permet de le retrouver en une seule requête indexée, au lieu de comparer chaque jeton avec bcrypt.
- **Rotation à chaque usage** : un refresh token sert une seule fois. La révocation passe par un `UPDATE` conditionnel (`WHERE revoked_at IS NULL`), qui sert de verrou optimiste. Si deux requêtes présentent le même jeton en même temps, une seule obtient une nouvelle paire, l'autre est rejetée.
- **Le compte est revérifié à chaque renouvellement** : un compte désactivé ne peut plus obtenir de nouveau jeton d'accès, même si son refresh token n'a pas expiré.
- L'utilisateur voit ses sessions actives (appareil, adresse IP) et peut toutes les révoquer.

## Conséquences

**Positives**
- Couper un accès prend effet en 15 minutes au plus, sans liste noire de JWT.
- Un refresh token volé puis utilisé est détecté : le jeton légitime ne fonctionne plus au renouvellement suivant.
- Une fuite de la table ne révèle aucun jeton utilisable.

**Négatives**
- Une table à purger régulièrement des jetons expirés ou révoqués.
- Pendant 15 minutes, un access token déjà émis reste valide après une révocation.
- Le repli de compatibilité pour les anciens jetons sans empreinte (comparaison bcrypt une par une) est lent. Il disparaîtra quand tous les anciens jetons auront expiré.

## Quand revoir cette décision

- Supprimer le repli bcrypt : la migration `0003` qui a introduit l'empreinte date de juin 2026, et les jetons durent 30 jours au plus. Le repli ne sert donc plus.
- Si une révocation immédiate devient nécessaire, par exemple pour un super-admin compromis : ajouter une vérification de version de session dans le JWT.
