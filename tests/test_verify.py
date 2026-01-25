"""
ULVS Verification Endpoint Tests

Tests for /v1/verify and /v1/verify/batch endpoints.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_verify_request_validation(client: AsyncClient):
    """Test request validation for missing fields."""
    response = await client.post("/v1/verify", json={})
    
    assert response.status_code == 422
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_verify_invalid_metric(client: AsyncClient):
    """Test validation rejects invalid metric names."""
    response = await client.post("/v1/verify", json={
        "input": "test",
        "actual_output": "test",
        "metrics": ["invalid_metric_name"],
    })
    
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_verify_response_structure(client: AsyncClient, sample_faithful_request: dict):
    """Test verification response has correct structure."""
    response = await client.post("/v1/verify", json=sample_faithful_request)
    
    # Either success or service unavailable (if Ollama not running)
    assert response.status_code in [200, 503]
    
    if response.status_code == 200:
        data = response.json()
        
        assert "verdict" in data
        assert data["verdict"] in ["PASS", "FAIL", "ERROR"]
        assert "score" in data
        assert 0.0 <= data["score"] <= 1.0
        assert "reason" in data
        assert "trace_id" in data
        assert "metrics" in data
        assert isinstance(data["metrics"], list)
        assert "latency_ms" in data


@pytest.mark.asyncio
async def test_verify_all_metrics(client: AsyncClient):
    """Test all available metrics can be requested."""
    metrics = [
        "faithfulness",
        "answer_relevancy",
        "hallucination",
        "toxicity",
        "bias",
        "contextual_precision",
        "contextual_recall",
        "contextual_relevancy",
    ]
    
    for metric in metrics:
        response = await client.post("/v1/verify", json={
            "input": "test query",
            "actual_output": "test response",
            "retrieval_context": ["test context"],
            "metrics": [metric],
        })
        
        # Validation should pass for all metrics
        assert response.status_code in [200, 503], f"Failed for metric: {metric}"


@pytest.mark.asyncio
async def test_verify_batch_request_validation(client: AsyncClient):
    """Test batch request validation."""
    # Empty items list
    response = await client.post("/v1/verify/batch", json={"items": []})
    assert response.status_code == 422
    
    # Missing items field
    response = await client.post("/v1/verify/batch", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_verify_batch_response_structure(client: AsyncClient, sample_batch_request: dict):
    """Test batch verification response structure."""
    response = await client.post("/v1/verify/batch", json=sample_batch_request)
    
    assert response.status_code in [200, 503]
    
    if response.status_code == 200:
        data = response.json()
        
        assert "results" in data
        assert "total_items" in data
        assert data["total_items"] == 2
        assert "passed_count" in data
        assert "failed_count" in data
        assert "error_count" in data
        assert "avg_score" in data
        assert "total_latency_ms" in data


@pytest.mark.asyncio
async def test_verify_with_expected_output(client: AsyncClient):
    """Test verification with expected output for comparison."""
    response = await client.post("/v1/verify", json={
        "input": "What is 2+2?",
        "actual_output": "4",
        "expected_output": "4",
        "metrics": ["faithfulness"],
    })
    
    assert response.status_code in [200, 503]


@pytest.mark.asyncio
async def test_verify_custom_threshold(client: AsyncClient):
    """Test verification with custom threshold."""
    response = await client.post("/v1/verify", json={
        "input": "test",
        "actual_output": "test response",
        "retrieval_context": ["test context"],
        "metrics": ["faithfulness"],
        "threshold": 0.9,  # High threshold
    })
    
    assert response.status_code in [200, 503]
