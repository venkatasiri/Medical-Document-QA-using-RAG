"""
Phase 1 health check tests.
"""

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.mark.asyncio
async def test_health_returns_200(client):
    response = await client.get("/api/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_health_response_structure(client):
    response = await client.get("/api/health")
    body = response.json()
    assert body["success"] is True
    assert "data" in body
    data = body["data"]
    assert "status" in data
    assert "version" in data
    assert "services" in data


@pytest.mark.asyncio
async def test_health_has_service_keys(client):
    response = await client.get("/api/health")
    services = response.json()["data"]["services"]
    assert "database" in services
    assert "vector_store" in services
    assert "llm" in services
