"""
ULVS Feedback Endpoint Tests

Tests for user feedback submission and retrieval.
"""

import uuid

import pytest
from httpx import AsyncClient


class TestFeedbackSubmission:
    """Tests for feedback submission endpoint."""

    @pytest.mark.asyncio
    async def test_submit_thumbs_up(self, client: AsyncClient):
        """Test thumbs up feedback submission."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "thumbs_up",
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] is True
        assert data["trace_id"] == trace_id

    @pytest.mark.asyncio
    async def test_submit_thumbs_down(self, client: AsyncClient):
        """Test thumbs down feedback submission."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "thumbs_down",
            "comment": "Response was not helpful",
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] is True

    @pytest.mark.asyncio
    async def test_submit_rating(self, client: AsyncClient):
        """Test numeric rating submission."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "rating",
            "rating": 5,
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] is True

    @pytest.mark.asyncio
    async def test_submit_comment(self, client: AsyncClient):
        """Test comment feedback submission."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "comment",
            "comment": "Great response, very helpful!",
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] is True

    @pytest.mark.asyncio
    async def test_invalid_trace_id(self, client: AsyncClient):
        """Test invalid trace_id format is rejected."""
        response = await client.post("/v1/feedback", json={
            "trace_id": "not-a-uuid",
            "feedback_type": "thumbs_up",
        })
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_rating_range(self, client: AsyncClient):
        """Test rating outside 1-5 range is rejected."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "rating",
            "rating": 10,  # Invalid - max is 5
        })
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_feedback_type(self, client: AsyncClient):
        """Test missing feedback_type is rejected."""
        trace_id = str(uuid.uuid4())
        
        response = await client.post("/v1/feedback", json={
            "trace_id": trace_id,
        })
        
        assert response.status_code == 422


class TestFeedbackRetrieval:
    """Tests for feedback retrieval endpoints."""

    @pytest.mark.asyncio
    async def test_get_feedback_stats(self, client: AsyncClient):
        """Test feedback statistics endpoint."""
        response = await client.get("/v1/feedback/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "total_traces_with_feedback" in data
        assert "total_feedback_count" in data
        assert "thumbs_up_count" in data
        assert "thumbs_down_count" in data

    @pytest.mark.asyncio
    async def test_get_feedback_by_trace(self, client: AsyncClient):
        """Test getting feedback for specific trace."""
        trace_id = str(uuid.uuid4())
        
        # Submit feedback first
        await client.post("/v1/feedback", json={
            "trace_id": trace_id,
            "feedback_type": "thumbs_up",
        })
        
        # Retrieve feedback
        response = await client.get(f"/v1/feedback/{trace_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["trace_id"] == trace_id
        assert "feedback" in data
        assert data["count"] >= 1

    @pytest.mark.asyncio
    async def test_get_feedback_nonexistent_trace(self, client: AsyncClient):
        """Test getting feedback for trace with no feedback."""
        trace_id = str(uuid.uuid4())
        
        response = await client.get(f"/v1/feedback/{trace_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["count"] == 0
