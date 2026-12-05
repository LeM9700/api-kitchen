# ADR-006 : chiffrement des secrets en base, une clé par usage, sans repli en clair

- **Statut** : acceptée
- **Date de la décision** : août 2026, étendue aux secrets MFA en septembre 2026 (documentée a posteriori en décembre 2026)

## Contexte

La base contient des secrets dont la fuite donnerait un accès direct :

- les **jetons OAuth** de connexion aux caisses (POS) des restaurants ;
- les **secrets TOTP** de double authentification des super-admins ;
- les **secrets TOTP** des comptes admin et staff des restaurants ;
- les données des **QR codes** d'accès aux écrans de cuisine (KDS).

Une sauvegarde volée, un accès en lecture à la base ou une requête SQL de trop suffiraient à exposer ces secrets s'ils étaient stockés en clair.

## Décision

1. **Chiffrement symétrique Fernet** (AES-128-CBC avec HMAC-SHA256, bibliothèque `cryptography`), dans `app/core/services/crypto.py`.
2. **Une clé distincte par usage** : `POS_TOKEN_ENCRYPTION_KEY`, `SUPER_ADMIN_MFA_ENCRYPTION_KEY`, `TENANT_MFA_ENCRYPTION_KEY`, `KDS_QR_ENCRYPTION_KEY`. La fuite d'une clé n'expose qu'une catégorie de secrets, et chaque clé peut être changée séparément.
3. **Échec fermé (fail closed).** Si la clé manque, le chiffrement lève `CryptoNotConfigured` au lieu de stocker le secret en clair. Un secret qu'on ne peut pas déchiffrer lève une erreur, au lieu d'être traité silencieusement comme une chaîne vide.
4. Les secrets TOTP déjà en base ont été chiffrés par une migration dédiée (`0057_encrypt_tenant_mfa_secrets`). Son retour arrière est volontairement sans effet : déchiffrer en masse remettrait les secrets en clair (voir l'[ADR-005](0005-migrations-sans-destruction.md)).
5. **Exception assumée** : si `KDS_QR_ENCRYPTION_KEY` est vide, la clé des QR codes KDS est dérivée du secret JWT, au lieu de faire échouer l'opération. Ces QR codes ne portent qu'un code d'association temporaire, et non un secret durable.
6. En CI, des clés de **test** dédiées sont fournies, pour que les tests de chiffrement s'exécutent réellement au lieu d'être ignorés.

## Conséquences

**Positives**
- Une copie de la base sans les clés ne révèle aucun secret.
- Une erreur de configuration se voit immédiatement, au lieu de dégrader silencieusement la sécurité.
- Le périmètre d'une fuite de clé est limité à un seul usage.

**Négatives**
- Quatre clés à générer, stocker et sauvegarder. **Perdre une clé rend les secrets correspondants irrécupérables** : les restaurants concernés doivent reconnecter leur caisse ou reconfigurer leur double authentification.
- La rotation des clés n'est pas encore outillée. Fernet la permet (`MultiFernet`), mais aucun script ne l'automatise aujourd'hui.

## Quand revoir cette décision

- Outiller la rotation avec `MultiFernet` : nouvelle clé en tête, anciennes clés acceptées en lecture, puis rechiffrement progressif.
- Aligner les QR codes KDS sur la règle commune (clé obligatoire en production), pour supprimer l'exception.
- Si une exigence de conformité l'impose, déplacer les clés vers un gestionnaire de secrets (KMS) plutôt que des variables d'environnement.
