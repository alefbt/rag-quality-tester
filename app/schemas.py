"""
ULVS - Universal Local Verification Station

Pydantic schemas for request/response validation.
These are domain-agnostic and work with any LLM output verification use case.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Verdict(str, Enum):
    """Verification verdict outcomes."""
    
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"


class MetricType(str, Enum):
    """
    Available verification metrics powered by local LLM judge.
    
    Based on RAG @ Discount specification:
    - Hallucination detection (core reliability metric)
    - Context recall (RAG retrieval quality)
    - Guardrails (safety, injection detection)
    - Anonymization (PII protection)
    - Agent trajectory (step-by-step reasoning)
    - Cost tracking (token/cost monitoring)
    """
    
    # Core RAG Metrics
    FAITHFULNESS = "faithfulness"
    ANSWER_RELEVANCY = "answer_relevancy"
    CONTEXTUAL_PRECISION = "contextual_precision"
    CONTEXTUAL_RECALL = "contextual_recall"
    CONTEXTUAL_RELEVANCY = "contextual_relevancy"
    
    # Hallucination Detection (ציון הזיות)
    HALLUCINATION = "hallucination"
    
    # Safety & Guardrails (מעקות בטיחות)
    TOXICITY = "toxicity"
    BIAS = "bias"
    INJECTION_DETECTION = "injection_detection"
    POLICY_VIOLATION = "policy_violation"
    
    # PII & Anonymization (הצלחת אנונימיזציה)
    PII_DETECTION = "pii_detection"
    
    # Agent Evaluation (הערכת מסלול סוכן)
    AGENT_TRAJECTORY = "agent_trajectory"
    
    # Composite - runs multiple metrics
    RAG_TRIAD = "rag_triad"
    FULL_SAFETY = "full_safety"


class VerifyRequest(BaseModel):
    """
    Generic verification request payload.
    
    This schema is domain-agnostic - it doesn't know or care whether
    you're verifying a banking chatbot, medical assistant, or code generator.
    The caller provides the context, ULVS provides the judgment.
    
    Supports all metrics from RAG @ Discount specification:
    - Hallucination detection
    - Context recall
    - Guardrails (injection, policy violations)
    - PII detection
    - Agent trajectory evaluation
    - Cost tracking
    """
    
    input: str = Field(
        ...,
        description="The original user query/prompt sent to the LLM",
        examples=["What is the capital of France?"]
    )
    actual_output: str = Field(
        ...,
        description="The LLM's actual response to be verified",
        examples=["The capital of France is Paris."]
    )
    retrieval_context: list[str] | None = Field(
        default=None,
        description="Retrieved context chunks used by RAG systems (optional)",
        examples=[["Paris is the capital and largest city of France."]]
    )
    expected_output: str | None = Field(
        default=None,
        description="Golden answer for comparison (optional)",
        examples=["Paris"]
    )
    metrics: list[MetricType] | None = Field(
        default=None,
        description="Specific metrics to evaluate. If None, uses default set.",
        examples=[[MetricType.FAITHFULNESS, MetricType.ANSWER_RELEVANCY]]
    )
    threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum score threshold to pass verification"
    )
    
    # Agent trajectory evaluation (הערכת מסלול סוכן)
    agent_steps: list[dict[str, Any]] | None = Field(
        default=None,
        description="List of agent steps/actions for trajectory evaluation",
        examples=[[{"step": 1, "action": "search", "result": "found document"}]]
    )
    
    # Cost tracking (מעקב עלויות)
    token_usage: dict[str, int] | None = Field(
        default=None,
        description="Token usage for cost calculation",
        examples=[{"prompt_tokens": 100, "completion_tokens": 50}]
    )
    
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Arbitrary metadata to attach to the trace (optional)"
    )


class MetricResult(BaseModel):
    """Result of a single metric evaluation."""
    
    name: str = Field(..., description="Name of the metric")
    score: float = Field(..., ge=0.0, le=1.0, description="Score between 0 and 1")
    passed: bool = Field(..., description="Whether this metric passed the threshold")
    reason: str | None = Field(default=None, description="Explanation from the judge LLM")


class VerifyResponse(BaseModel):
    """
    Verification response payload.
    
    Returns a clear verdict along with detailed scoring breakdown.
    The trace_id links to Opik for full observability.
    
    Includes cost tracking (מעקב עלויות) for token/cost monitoring.
    """
    
    verdict: Verdict = Field(
        ...,
        description="Overall verification verdict: PASS, FAIL, or ERROR"
    )
    score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Aggregate score (average of all metric scores)"
    )
    reason: str = Field(
        ...,
        description="Human-readable explanation of the verdict"
    )
    trace_id: UUID = Field(
        default_factory=uuid4,
        description="Unique trace ID for observability (links to Opik)"
    )
    metrics: list[MetricResult] = Field(
        default_factory=list,
        description="Detailed breakdown of each metric evaluated"
    )
    latency_ms: float = Field(
        ...,
        ge=0.0,
        description="Total verification latency in milliseconds"
    )
    
    # Cost tracking (מעקב עלויות)
    token_usage: dict[str, int] | None = Field(
        default=None,
        description="Token usage for this verification"
    )
    estimated_cost_usd: float | None = Field(
        default=None,
        description="Estimated cost in USD (if cost tracking enabled)"
    )
    
    # PII detection results
    pii_detected: list[str] | None = Field(
        default=None,
        description="List of PII types detected (if PII detection enabled)"
    )
    
    # Guardrails results
    guardrails_triggered: list[str] | None = Field(
        default=None,
        description="List of guardrails that were triggered"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp of verification"
    )


class BatchVerifyRequest(BaseModel):
    """Batch verification for multiple items at once."""
    
    items: list[VerifyRequest] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="List of items to verify (max 100)"
    )


class BatchVerifyResponse(BaseModel):
    """Batch verification response."""
    
    results: list[VerifyResponse] = Field(..., description="Results for each item")
    total_items: int = Field(..., description="Total number of items processed")
    passed_count: int = Field(..., description="Number of items that passed")
    failed_count: int = Field(..., description="Number of items that failed")
    error_count: int = Field(..., description="Number of items with errors")
    avg_score: float = Field(..., description="Average score across all items")
    total_latency_ms: float = Field(..., description="Total processing time")


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: str = Field(..., description="Service status")
    ollama_status: str = Field(..., description="Ollama connection status")
    opik_status: str = Field(..., description="Opik connection status")
    version: str = Field(..., description="ULVS version")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """Standard error response."""
    
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    trace_id: UUID | None = Field(default=None, description="Trace ID if available")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# User Feedback (ציון משוב משתמשים)
# =============================================================================

class FeedbackType(str, Enum):
    """User feedback types."""
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"
    RATING = "rating"
    COMMENT = "comment"


class UserFeedbackRequest(BaseModel):
    """
    User feedback submission.
    
    Implements ציון משוב משתמשים (User Feedback Score) from RAG @ Discount spec.
    Captures thumbs up/down linked to conversation trace.
    """
    
    trace_id: UUID = Field(
        ...,
        description="The trace ID of the verification to provide feedback for"
    )
    feedback_type: FeedbackType = Field(
        ...,
        description="Type of feedback"
    )
    rating: int | None = Field(
        default=None,
        ge=1,
        le=5,
        description="Numeric rating (1-5) if feedback_type is RATING"
    )
    comment: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional text comment"
    )
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Additional metadata"
    )


class UserFeedbackResponse(BaseModel):
    """Response after submitting feedback."""
    
    success: bool = Field(..., description="Whether feedback was recorded")
    feedback_id: UUID = Field(default_factory=uuid4, description="Unique feedback ID")
    trace_id: UUID = Field(..., description="Associated trace ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# PII Detection (הצלחת אנונימיזציה)
# =============================================================================

class PIIType(str, Enum):
    """Types of PII that can be detected."""
    EMAIL = "email"
    PHONE = "phone"
    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    BANK_ACCOUNT = "bank_account"
    ID_NUMBER = "id_number"
    NAME = "name"
    ADDRESS = "address"
    DATE_OF_BIRTH = "date_of_birth"
    IP_ADDRESS = "ip_address"
    PASSPORT = "passport"
    DRIVER_LICENSE = "driver_license"


class PIIDetectionResult(BaseModel):
    """Result of PII detection scan."""
    
    pii_found: bool = Field(..., description="Whether any PII was detected")
    pii_types: list[PIIType] = Field(
        default_factory=list,
        description="Types of PII found"
    )
    pii_count: int = Field(default=0, description="Number of PII instances found")
    anonymized_text: str | None = Field(
        default=None,
        description="Text with PII masked/replaced (if anonymization enabled)"
    )
    risk_level: str = Field(
        default="none",
        description="Risk level: none, low, medium, high, critical"
    )
