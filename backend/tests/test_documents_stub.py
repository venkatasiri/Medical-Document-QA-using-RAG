"""
Phase 1 → Phase 2: legacy stub tests updated to match real implementation.
"""

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.mark.asyncio
async def test_list_documents_returns_200(client):
    """Document list endpoint returns 200 with correct envelope."""
    response = await client.get("/api/documents")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_document_not_found(client):
    response = await client.get("/api/documents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_document_not_found(client):
    response = await client.delete("/api/documents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_conversations_returns_empty(client):
    response = await client.get("/api/conversations")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] == []
