"""
ULVS Health Endpoint Tests

Tests for /health and /ready endpoints.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    """Test health check returns valid response."""
    response = await client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    
    assert "status" in data
    assert data["status"] in ["healthy", "degraded"]
    assert "ollama_status" in data
    assert "opik_status" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_ready_endpoint_structure(client: AsyncClient):
    """Test readiness check response structure."""
    response = await client.get("/ready")
    
    # May be 200 or 503 depending on Ollama availability
    assert response.status_code in [200, 503]
    
    if response.status_code == 200:
        data = response.json()
        assert data.get("ready") is True


@pytest.mark.asyncio
async def test_docs_endpoint(client: AsyncClient):
    """Test OpenAPI docs are accessible."""
    response = await client.get("/docs")
    
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_openapi_schema(client: AsyncClient):
    """Test OpenAPI schema is valid."""
    response = await client.get("/openapi.json")
    
    assert response.status_code == 200
    data = response.json()
    
    assert "openapi" in data
    assert "info" in data
    assert "paths" in data
    assert data["info"]["title"] == "ULVS - Universal Local Verification Station"
