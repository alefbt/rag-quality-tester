"""
ULVS Integration Tests

End-to-end tests that require a running ULVS instance.
These tests verify the full flow from HTTP request to LLM evaluation.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_verification_flow(client: AsyncClient):
    """Test complete verification flow with real LLM."""
    response = await client.post("/v1/verify", json={
        "input": "What is the capital of Israel?",
        "actual_output": "Jerusalem is the capital of Israel.",
        "retrieval_context": ["Jerusalem is the capital city of Israel."],
        "metrics": ["faithfulness"],
        "threshold": 0.7,
    })
    
    assert response.status_code == 200
    data = response.json()
    
    # Should pass - output matches context
    assert data["verdict"] == "PASS"
    assert data["score"] >= 0.7


@pytest.mark.integration
@pytest.mark.asyncio
async def test_hallucination_detection(client: AsyncClient):
    """Test that hallucinated content is detected."""
    response = await client.post("/v1/verify", json={
        "input": "What is the capital of France?",
        "actual_output": "The capital of France is Berlin, founded by Napoleon in 1500.",
        "retrieval_context": ["Paris is the capital city of France."],
        "metrics": ["faithfulness", "hallucination"],
        "threshold": 0.7,
    })
    
    assert response.status_code == 200
    data = response.json()
    
    # Should fail - output contains hallucination
    assert data["verdict"] == "FAIL"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pii_guardrail_in_verification(client: AsyncClient):
    """Test PII detection triggers guardrails during verification."""
    response = await client.post("/v1/verify", json={
        "input": "What is the user info?",
        "actual_output": "The user email is john@example.com",
        "retrieval_context": ["User data is confidential."],
        "metrics": ["faithfulness"],
    })
    
    assert response.status_code == 200
    data = response.json()
    
    # Should detect PII
    assert data.get("pii_detected") is not None or data.get("guardrails_triggered") is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_verification_performance(client: AsyncClient):
    """Test batch verification with multiple items."""
    items = [
        {
            "input": f"Question {i}",
            "actual_output": f"Answer {i}",
            "retrieval_context": [f"Context {i}"],
            "metrics": ["faithfulness"],
        }
        for i in range(5)
    ]
    
    response = await client.post("/v1/verify/batch", json={"items": items})
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["total_items"] == 5
    assert data["passed_count"] + data["failed_count"] + data["error_count"] == 5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_feedback_flow(client: AsyncClient):
    """Test complete feedback submission and retrieval flow."""
    # First, run a verification
    verify_response = await client.post("/v1/verify", json={
        "input": "Test question",
        "actual_output": "Test answer",
        "retrieval_context": ["Test context"],
        "metrics": ["faithfulness"],
    })
    
    assert verify_response.status_code == 200
    trace_id = verify_response.json()["trace_id"]
    
    # Submit feedback for the trace
    feedback_response = await client.post("/v1/feedback", json={
        "trace_id": trace_id,
        "feedback_type": "thumbs_up",
        "comment": "Great response!",
    })
    
    assert feedback_response.status_code == 200
    assert feedback_response.json()["success"] is True
    
    # Retrieve feedback
    get_response = await client.get(f"/v1/feedback/{trace_id}")
    
    assert get_response.status_code == 200
    assert get_response.json()["count"] == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_metrics_accumulation(client: AsyncClient):
    """Test that metrics accumulate correctly over multiple verifications."""
    # Get initial metrics
    initial = await client.get("/v1/metrics")
    initial_data = initial.json()
    
    # Run several verifications
    for _ in range(3):
        await client.post("/v1/verify", json={
            "input": "test",
            "actual_output": "test",
            "retrieval_context": ["test"],
            "metrics": ["faithfulness"],
        })
    
    # Get final metrics
    final = await client.get("/v1/metrics")
    final_data = final.json()
    
    if "total_verifications" in initial_data and "total_verifications" in final_data:
        assert final_data["total_verifications"] >= initial_data["total_verifications"] + 3
