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
