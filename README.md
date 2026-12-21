# api-kitchen

[![CI](https://github.com/LeM9700/api-kitchen/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeM9700/api-kitchen/actions/workflows/ci.yml)

API backend FastAPI (Python 3.12+) pour une plateforme SaaS multi-tenant de gestion de
restaurants : catalogue, commandes, paiements Stripe Connect, stock, livraison, fidélité,
promotions, RH, HACCP et notifications push/temps réel.

## Pourquoi ce projet

Ancien manager dans une grande franchise de restauration, j'ai vu de l'intérieur ce que les
outils de gestion apportent à une chaîne : maîtrise de la masse salariale, du stock et des
pertes. Les petits restaurants indépendants n'y ont pas accès, et dépendent de plus en plus
des plateformes de livraison pour leurs commandes. api-kitchen vise à leur donner ces outils
pour **dégager de la marge** (main-d'œuvre, stock) et **reprendre la main sur leur relation
client** face aux plateformes.

## Architecture en bref

- Isolation multi-tenant par **schéma PostgreSQL dédié par restaurant** (`tenant_{slug}`)
- Worker arq séparé pour les jobs et les tâches planifiées, statistiques précalculées dans MongoDB
- Secrets chiffrés en base, refresh tokens révocables, migrations sans destruction de données

Chaque choix structurant est expliqué dans [`docs/adr/`](docs/adr/README.md) : contexte,
options envisagées, décision, coût et conditions de remise en question.

## Contribuer

`main` est protégée : toute modification passe par une pull request, et le merge n'est
possible que si la CI est verte (lint Ruff, puis migrations et tests sur PostgreSQL,
MongoDB et Redis). L'audit des dépendances tourne dans un job séparé et chaque lundi.

Messages de commit au format [Conventional Commits](https://www.conventionalcommits.org/fr/).

## Stack

- **API** : FastAPI, SQLAlchemy 2.0 (async) + asyncpg, `slowapi` (rate limiting)
- **Bases de données** : PostgreSQL (métier, par schéma tenant), MongoDB (stats précalculées,
  événements de connexion), Redis (cache/rate limit/révocation token/pub-sub WebSocket)
- **Jobs asynchrones** : `arq` (worker séparé — emails, alertes stock, agrégations, cron)
- **Auth** : JWT (PyJWT, HS256), refresh tokens en DB, MFA TOTP (admin/super-admin)
- **Paiements** : Stripe + Stripe Connect (reversements multi-tenant)
- **Médias** : Cloudinary
- **Observabilité** : Sentry (optionnel, activé via `SENTRY_DSN`)
- **Déploiement** : Railway (`railpack.json`)

## Prérequis

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) pour la gestion des dépendances
- PostgreSQL 16, MongoDB 7, Redis 7 (localement, via Docker ou installation native)

## Installation

```bash
uv sync --frozen --extra dev
cp .env.example .env
# éditer .env avec des identifiants réels (voir docs/local-testing.md pour Postgres via Docker)
uv run alembic upgrade head
```

## Lancer l'API en local

```bash
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger UI : http://127.0.0.1:8000/docs (désactivé si `ENVIRONMENT=production`).

## Lancer le worker (jobs asynchrones)

```bash
uv run python -m arq worker.main.WorkerSettings
```

Voir [docs/modules/worker.md](docs/modules/worker.md) pour le détail des tasks et cron jobs.

## Tests

```bash
uv run pytest -v --tb=short
```

Voir [docs/local-testing.md](docs/local-testing.md) pour la configuration complète (Postgres
de test, variables d'environnement). Certains tests d'intégration se `skip` automatiquement
si la base de test n'est pas accessible.

Dernière exécution complète vérifiée le 17/12/2026 : `1323 passed, 1 skipped` (Postgres, Mongo
et Redis locaux, migrations à jour).

## Test de charge

Un script [k6](https://k6.io/) basique couvre les 3 endpoints les plus critiques (catalogue,
création commande, listing commandes) : [scripts/load-test.js](scripts/load-test.js).

```bash
k6 run scripts/load-test.js
# ou contre un environnement de staging :
k6 run -e BASE_URL=https://staging.example.com scripts/load-test.js
```

Le script crée son propre tenant/produit de test dans son étape `setup()` — exécutable sans jeu de
données préexistant. Objectif : établir une baseline de latence (p95 par endpoint), pas un test de
rupture — ajuster `vus`/`duration` dans `options.scenarios` pour aller plus loin.

## Migrations

```bash
uv run alembic upgrade head          # appliquer
uv run alembic downgrade -1          # revenir en arrière d'une révision
uv run alembic check                 # vérifier que les modèles ORM correspondent aux migrations
```

Les migrations appliquent le DDL à **tous les tenants existants** (boucle sur `public.tenants`).
Un nouveau tenant est provisionné via `Base.metadata.create_all` dans
`app/core/tenancy/provisioning.py`. Toute modification doit être présente dans la migration
Alembic et les modèles enregistrés dans `app/core/database/tenant_models.py`, avec des seeds
cohérents pour les tenants neufs et existants.

La migration HACCP `haccp_p1_20261003` est additive et refuse le downgrade destructif.
Consulter [la procédure de livraison de la phase 1](docs/operations/haccp-phase1-production.md)
avant son déploiement ou un retour à la version précédente de l'application.

## Endpoints d'exploitation

- `GET /health` — liveness probe (process vivant, pas de dépendance DB)
- `GET /health/ready` — readiness probe (vérifie Postgres `SELECT 1` + Redis `PING`, 503 si l'un échoue)

## Déploiement (Railway)

Le déploiement passe par `railpack.json` : la `startCommand` exécute les migrations
(`alembic upgrade head`) puis démarre `uvicorn`. Le **worker ARQ est un second process** et doit
être déclaré comme un service Railway distinct dans le même projet, avec sa propre start command :

```
python -m arq worker.main.WorkerSettings
```

Variables d'environnement requises : voir `.env.example`. À définir sur Railway (jamais commitées) :
`DATABASE_URL`, `MONGO_URL`, `ARQ_REDIS_URL`, `REDIS_URL`, `JWT_SECRET`, `STRIPE_SECRET_KEY`,
`STRIPE_WEBHOOK_SECRET`, `CLOUDINARY_*`, `CORS_ORIGINS`, `APP_BASE_URL`, `ENVIRONMENT=production`,
`MAPBOX_ACCESS_TOKEN` (géocodage et zones par temps de trajet, voir `docs/modules/delivery.md`),
et optionnellement `SENTRY_DSN`, `JWT_HMAC_SECRET`, `KDS_QR_ENCRYPTION_KEY`,
`STRIPE_WEBHOOK_CONNECT_SECRET`, `SMTP_*`, `APNS_*`, `FCM_*`.

Procédures de rollback, replay webhook Stripe et restart worker : voir [RUNBOOK.md](RUNBOOK.md).
Politique de confidentialité (base technique, à valider juridiquement) : voir [PRIVACY.md](PRIVACY.md).

## Documentation par module

Voir [docs/modules/](docs/modules/) — un fichier par module métier (auth, catalog, orders,
payments, stock, loyalty, promotions, delivery, admin, kds, worker).

## Structure

```
app/
  core/           # config, DB, auth, tenancy, HTTP (deps/erreurs/middlewares)
  modules/        # un dossier par domaine métier (auth, catalog, orders, payments, ...)
alembic/versions/ # migrations, une par changement de schéma
worker/           # définitions et tasks du worker arq
tests/            # tests pytest (asyncio_mode=auto)
docs/modules/      # documentation détaillée par module
```
