"""Couverture transverse de ``require_tenant_slug`` (app.core.http.deps) sur toutes
les routes publiques qui en dependent.

Chaque route doit rejeter 400 MISSING_TENANT_SLUG quand l'en-tete ``X-Tenant-Slug``
est absent, OU quand il ne contient que des espaces (``.strip()`` cote dependance).
``/orders`` est volontairement absent : le tenant y vient du JWT pour les clients
authentifies, et du header uniquement pour le flux invite (couvert par ses propres
tests, voir test_orders.py) -- hors perimetre de ce correctif.
"""

import pytest

from app.main import app

# (method, url, kwargs httpx) pour chaque route publique dependant de require_tenant_slug.
_PUBLIC_TENANT_ROUTES = [
    ("get", "/api/v1/catalog/menus", {}),
    ("get", "/api/v1/catalog/menus/1", {}),
    ("get", "/api/v1/catalog/categories", {}),
    ("get", "/api/v1/catalog/categories/1/products", {}),
    ("get", "/api/v1/catalog/products", {}),
    ("get", "/api/v1/catalog/products/suggestions?q=ab", {}),
    ("get", "/api/v1/catalog/products/featured", {}),
    ("get", "/api/v1/catalog/products/1", {}),
    ("get", "/api/v1/catalog/extras", {}),
    ("get", "/api/v1/catalog/allergens", {}),
    ("get", "/api/v1/catalog/products/1/allergens", {}),
    ("get", "/api/v1/catalog/dietary-tags", {}),
    ("get", "/api/v1/catalog/products/1/images", {}),
    ("get", "/api/v1/promotions", {}),
    ("get", "/api/v1/delivery/zones", {}),
    ("get", "/api/v1/delivery/availability", {}),
    (
        "post",
        "/api/v1/customer/register",
        {"json": {"email": "a@b.com", "password": "Aa1!aaaa", "full_name": "A B"}},
    ),
    ("post", "/api/v1/customer/phone/start", {"json": {"phone": "+33612345678"}}),
    (
        "post",
        "/api/v1/customer/register-phone",
        {"json": {"phone": "+33612345678", "first_name": "A", "last_name": "B"}},
    ),
    (
        "post",
        "/api/v1/customer/phone/verify",
        {"json": {"phone": "+33612345678", "code": "123456"}},
    ),
]

_IDS = [f"{method.upper()} {url.split('?')[0]}" for method, url, _ in _PUBLIC_TENANT_ROUTES]


@pytest.fixture(autouse=True)
def _arq_pool_stub():
    """``/catalog/products`` depend de ``get_arq_pool`` (app.state.arq_pool) meme
    sur le chemin d'erreur -- absent sans lifespan FastAPI demarre (voir le meme
    pattern dans test_catalog_provider.py). None suffit : jamais appele avant le
    rejet 400 MISSING_TENANT_SLUG (les sous-dependances sont resolues avant la
    validation du corps/la logique metier)."""
    had_arq_pool = hasattr(app.state, "arq_pool")
    previous = getattr(app.state, "arq_pool", None)
    app.state.arq_pool = None
    try:
        yield
    finally:
        if had_arq_pool:
            app.state.arq_pool = previous
        else:
            del app.state.arq_pool


@pytest.mark.parametrize("method,url,kwargs", _PUBLIC_TENANT_ROUTES, ids=_IDS)
async def test_missing_tenant_header_rejected(client, method, url, kwargs):
    response = await getattr(client, method)(url, **kwargs)

    assert response.status_code == 400
    assert response.json()["code"] == "MISSING_TENANT_SLUG"


@pytest.mark.parametrize("method,url,kwargs", _PUBLIC_TENANT_ROUTES, ids=_IDS)
async def test_whitespace_only_tenant_header_rejected(client, method, url, kwargs):
    headers = {"X-Tenant-Slug": "   "}
    response = await getattr(client, method)(url, headers=headers, **kwargs)

    assert response.status_code == 400
    assert response.json()["code"] == "MISSING_TENANT_SLUG"
