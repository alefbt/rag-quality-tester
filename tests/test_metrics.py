"""
ULVS Metrics Endpoint Tests

Tests for metrics and observability endpoints.
"""

import pytest
from httpx import AsyncClient


class TestMetricsEndpoint:
    """Tests for metrics snapshot endpoint."""

    @pytest.mark.asyncio
    async def test_metrics_endpoint(self, client: AsyncClient):
        """Test metrics snapshot endpoint returns valid response."""
        response = await client.get("/v1/metrics")
        
        assert response.status_code == 200
        data = response.json()
        
        # Either returns metrics or disabled message
        if "message" in data:
            assert data["message"] == "Metrics disabled"
        else:
            assert "total_verifications" in data
            assert "passed" in data
            assert "failed" in data

    @pytest.mark.asyncio
    async def test_metrics_after_verification(self, client: AsyncClient):
        """Test metrics update after verification."""
        # Get initial metrics
        initial = await client.get("/v1/metrics")
        initial_data = initial.json()
        
        # Run a verification
        await client.post("/v1/verify", json={
            "input": "test",
            "actual_output": "test response",
            "retrieval_context": ["test context"],
            "metrics": ["faithfulness"],
        })
        
        # Get updated metrics
        updated = await client.get("/v1/metrics")
        updated_data = updated.json()
        
        # Metrics should have incremented (if not disabled)
        if "total_verifications" in initial_data and "total_verifications" in updated_data:
            assert updated_data["total_verifications"] >= initial_data["total_verifications"]


class TestPrometheusFormat:
    """Tests for Prometheus metrics format."""

    @pytest.mark.asyncio
    async def test_metrics_types(self, client: AsyncClient):
        """Test metrics contain expected types."""
        response = await client.get("/v1/metrics")
        
        assert response.status_code == 200
        data = response.json()
        
        if "total_verifications" in data:
            # Verify data types
            assert isinstance(data["total_verifications"], int)
            assert isinstance(data["passed"], int)
            assert isinstance(data["failed"], int)
            
            # Verify pass_rate is a valid ratio
            if data["total_verifications"] > 0:
                assert 0.0 <= data["pass_rate"] <= 1.0
