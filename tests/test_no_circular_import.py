"""Non-regression : cycle d'import au chargement autour de ``app.modules.auth.service``.

Cycle casse : ``tenant_models`` -> ``loyalty`` -> ``loyalty.account.service``
-> ``customer.service`` -> ``auth.service`` -> ``tenancy.provisioning``
-> ``tenant_models``. Importer ``app.modules.customer.router`` en PREMIER
(comme un test ou un script isole) levait :

    ImportError: cannot import name 'issue_tokens' from partially
    initialized module 'app.modules.auth.service'

Corrige en important ``provision_tenant`` localement dans ``register()``.
Le test tourne dans un sous-processus Python neuf : dans le processus pytest,
``conftest.py`` a deja importe l'application et masquerait le cycle.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Valeurs factices : suffisantes pour charger la config, aucune connexion reelle.
FAKE_ENV = {
    "DATABASE_URL": "postgresql+asyncpg://u:p@localhost/d",
    "MONGO_URL": "mongodb://localhost/d",
    "ARQ_REDIS_URL": "redis://localhost",
    "STRIPE_SECRET_KEY": "sk_test",
    "STRIPE_WEBHOOK_SECRET": "whsec_test",
    "JWT_SECRET": "xxxxxxxx",
    "CLOUDINARY_CLOUD_NAME": "x",
    "CLOUDINARY_API_KEY": "x",
    "CLOUDINARY_API_SECRET": "x",
    "REDIS_URL": "redis://localhost",
}


def test_customer_router_imports_first_without_circular_import_error():
    env = {**os.environ, **FAKE_ENV}
    result = subprocess.run(
        [sys.executable, "-c", "import app.modules.customer.router"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert "ImportError" not in result.stderr, result.stderr
    assert result.returncode == 0, result.stderr
