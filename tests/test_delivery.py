async def test_delivery_check_requires_auth(client):
    response = await client.post("/api/v1/delivery/check", json={"lat": 48.8566, "lng": 2.3522})
    assert response.status_code == 401


async def test_list_zones_requires_tenant_header(client):
    response = await client.get("/api/v1/delivery/zones")

    assert response.status_code == 400
    assert response.json()["code"] == "MISSING_TENANT_SLUG"


async def test_availability_requires_tenant_header(client):
    response = await client.get("/api/v1/delivery/availability")

    assert response.status_code == 400
    assert response.json()["code"] == "MISSING_TENANT_SLUG"


async def test_zones_listing_is_rate_limited(client):
    """Miroir de test_public_menu_listing_is_rate_limited (test_catalog_menus_phase3.py) :
    meme garde-fou require_tenant_slug() appelee dans le corps -- les requetes rejetees en
    400 MISSING_TENANT_SLUG doivent rester comptees par @limiter.limit('60/minute')."""
    statuses = [
        (await client.get("/api/v1/delivery/zones")).status_code
        for _ in range(61)
    ]

    assert statuses[:60] == [400] * 60
    assert statuses[60] == 429
