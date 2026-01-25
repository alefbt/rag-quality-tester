"""
ULVS - Universal Local Verification Station

Main FastAPI application entry point.
This is the "Black Box" - a stateless verification endpoint that any external
system can call to validate LLM outputs.
"""

import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from uuid import uuid4

import structlog
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.llm.ollama_judge import OllamaJudge
from app.metrics import MetricsExporter
from app.schemas import (
    BatchVerifyRequest,
    BatchVerifyResponse,
    ErrorResponse,
    HealthResponse,
    MetricResult,
    UserFeedbackRequest,
    UserFeedbackResponse,
    Verdict,
    VerifyRequest,
    VerifyResponse,
)
from app.tracing import TracingManager

# Structured logging setup
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)

# Global instances (initialized in lifespan)
judge: OllamaJudge | None = None
metrics_exporter: MetricsExporter | None = None
tracer: TracingManager | None = None
guardrails: "GuardrailsManager | None" = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.
    
    Initializes connections to Ollama, Opik, and Prometheus on startup.
    Cleans up resources on shutdown.
    """
    global judge, metrics_exporter, tracer, guardrails
    
    settings = get_settings()
    logger.info("Starting ULVS", version=settings.app_version)
    
    # Initialize guardrails
    from app.guardrails import GuardrailsManager
    guardrails = GuardrailsManager(
        enable_pii=True,
        enable_injection=True,
        enable_policy=True,
    )
    
    # Initialize components
    judge = OllamaJudge(
        host=settings.ollama_host,
        model=settings.ollama_model,
        temperature=settings.ollama_temperature,
        num_ctx=settings.ollama_num_ctx,
        timeout=settings.ollama_timeout,
    )
    
    if settings.metrics_enabled:
        metrics_exporter = MetricsExporter(
            pushgateway_url=settings.prometheus_pushgateway,
            job_name=settings.prometheus_job_name,
        )
    
    if settings.opik_enabled:
        tracer = TracingManager(
            host=settings.opik_host,
            project=settings.opik_project,
        )
    
    # Verify Ollama connection
    try:
        await judge.health_check()
        logger.info("Ollama connection verified", model=settings.ollama_model)
    except Exception as e:
        logger.warning("Ollama not ready, will retry on first request", error=str(e))
    
    yield
    
    # Cleanup
    logger.info("Shutting down ULVS")
    if judge:
        await judge.close()


# Create FastAPI app
app = FastAPI(
    title="ULVS - Universal Local Verification Station",
    description="""
    A stateless, domain-agnostic Black Box for verifying LLM outputs.
    
    **Core Philosophy:** "Verify then Trust"
    
    ULVS uses local models (Prometheus 2 via Ollama) to evaluate:
    - Faithfulness: Does the output match the context?
    - Relevancy: Is the output relevant to the query?
    - Hallucination: Did the LLM make things up?
    - Safety: Is the output toxic or biased?
    
    **Key Features:**
    - 100% local - zero data leakage
    - Zero incremental cost - no API calls to OpenAI/Anthropic
    - Full observability via Opik and Prometheus
    """,
    version=get_settings().app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware for cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Exception Handlers
# =============================================================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    trace_id = uuid4()
    logger.exception("Unhandled exception", trace_id=str(trace_id), error=str(exc))
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="InternalServerError",
            message="An unexpected error occurred",
            trace_id=trace_id,
        ).model_dump(mode="json"),
    )


# =============================================================================
# Health Endpoints
# =============================================================================

@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Health check",
)
async def health_check() -> HealthResponse:
    """
    Basic health check endpoint.
    
    Returns the status of ULVS and its dependencies (Ollama, Opik).
    """
    settings = get_settings()
    
    # Check Ollama
    ollama_status = "unknown"
    if judge:
        try:
            await judge.health_check()
            ollama_status = "healthy"
        except Exception:
            ollama_status = "unhealthy"
    
    # Check Opik
    opik_status = "disabled"
    if tracer and settings.opik_enabled:
        try:
            await tracer.health_check()
            opik_status = "healthy"
        except Exception:
            opik_status = "unhealthy"
    
    return HealthResponse(
        status="healthy" if ollama_status == "healthy" else "degraded",
        ollama_status=ollama_status,
        opik_status=opik_status,
        version=settings.app_version,
    )


@app.get(
    "/ready",
    response_model=dict,
    tags=["Health"],
    summary="Readiness check",
)
async def readiness_check() -> dict:
    """
    Readiness probe for Kubernetes/Docker.
    
    Returns 200 only if the service is fully ready to accept traffic.
    """
    if not judge:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge not initialized",
        )
    
    try:
        await judge.health_check()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Ollama not ready: {e}",
        )
    
    return {"ready": True}


# =============================================================================
# Core Verification Endpoints
# =============================================================================

@app.post(
    "/v1/verify",
    response_model=VerifyResponse,
    tags=["Verification"],
    summary="Verify LLM output",
    responses={
        200: {"description": "Verification completed"},
        500: {"model": ErrorResponse, "description": "Verification failed"},
    },
)
async def verify(request: VerifyRequest) -> VerifyResponse:
    """
    Verify a single LLM output.
    
    This is the core Black Box endpoint. Send any LLM output and get back
    a verdict (PASS/FAIL) with detailed scoring and reasoning.
    
    **Request:**
    - `input`: The original user query
    - `actual_output`: The LLM's response to verify
    - `retrieval_context`: (optional) RAG context chunks
    - `expected_output`: (optional) Golden answer for comparison
    - `metrics`: (optional) Specific metrics to evaluate
    - `threshold`: (optional) Minimum score to pass (default: 0.7)
    
    **Response:**
    - `verdict`: PASS, FAIL, or ERROR
    - `score`: Aggregate score (0-1)
    - `reason`: Human-readable explanation
    - `trace_id`: Link to Opik for full trace
    - `metrics`: Detailed breakdown per metric
    """
    if not judge:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Verification service not ready",
        )
    
    trace_id = uuid4()
    start_time = time.perf_counter()
    settings = get_settings()
    
    logger.info(
        "Verification started",
        trace_id=str(trace_id),
        metrics=request.metrics,
    )
    
    # Initialize response fields for guardrails
    pii_detected: list[str] | None = None
    guardrails_triggered: list[str] | None = None
    
    try:
        # Start trace
        if tracer:
            await tracer.start_trace(
                trace_id=trace_id,
                input_data=request.model_dump(),
            )
        
        # Run guardrails checks on input and output
        if guardrails:
            # Check input for injections
            input_check = guardrails.check_all(request.input)
            
            # Check output for PII and policy violations
            output_check = guardrails.check_all(request.actual_output)
            
            # Collect triggered guardrails
            triggered = []
            
            # Check injection in input
            injection_result = input_check.get("injection")
            if injection_result and not injection_result.passed:
                triggered.append("injection_detected")
            
            # Check PII in output
            pii_result = output_check.get("pii")
            if pii_result and not pii_result.passed:
                pii_detected = pii_result.details.get("pii_types", [])
                triggered.append("pii_detected")
            
            # Check policy in output
            policy_result = output_check.get("policy")
            if policy_result and not policy_result.passed:
                triggered.append("policy_violation")
            
            if triggered:
                guardrails_triggered = triggered
        
        # Determine which metrics to run
        metrics_to_run = request.metrics or [
            m for m in settings.default_metrics
        ]
        
        # Run evaluation via LLM Judge + Ollama
        results = await judge.evaluate(
            input_text=request.input,
            actual_output=request.actual_output,
            retrieval_context=request.retrieval_context,
            expected_output=request.expected_output,
            metrics=metrics_to_run,
            threshold=request.threshold,
        )
        
        # Calculate aggregate score and verdict
        if not results:
            raise ValueError("No evaluation results returned")
        
        avg_score = sum(r.score for r in results) / len(results)
        all_passed = all(r.passed for r in results)
        
        # Factor in guardrails - if any triggered, fail the verification
        if guardrails_triggered:
            all_passed = False
            avg_score = min(avg_score, 0.5)  # Cap score at 0.5 if guardrails triggered
        
        verdict = Verdict.PASS if all_passed else Verdict.FAIL
        
        # Build reason from individual metric reasons
        reasons = [f"{r.name}: {r.reason}" for r in results if r.reason]
        if guardrails_triggered:
            reasons.append(f"Guardrails triggered: {', '.join(guardrails_triggered)}")
        combined_reason = " | ".join(reasons) if reasons else (
            "All metrics passed" if all_passed else "One or more metrics failed"
        )
        
        latency_ms = (time.perf_counter() - start_time) * 1000
        
        response = VerifyResponse(
            verdict=verdict,
            score=avg_score,
            reason=combined_reason,
            trace_id=trace_id,
            metrics=results,
            latency_ms=latency_ms,
            pii_detected=pii_detected,
            guardrails_triggered=guardrails_triggered,
        )
        
        # Record metrics
        if metrics_exporter:
            metrics_exporter.record_verification(
                verdict=verdict,
                score=avg_score,
                latency_ms=latency_ms,
            )
        
        # End trace
        if tracer:
            await tracer.end_trace(
                trace_id=trace_id,
                output_data=response.model_dump(mode="json"),
                verdict=verdict,
                score=avg_score,
            )
        
        logger.info(
            "Verification completed",
            trace_id=str(trace_id),
            verdict=verdict,
            score=avg_score,
            latency_ms=latency_ms,
        )
        
        return response
        
    except Exception as e:
        latency_ms = (time.perf_counter() - start_time) * 1000
        logger.exception("Verification failed", trace_id=str(trace_id), error=str(e))
        
        # Record error metric
        if metrics_exporter:
            metrics_exporter.record_error()
        
        # End trace with error
        if tracer:
            await tracer.end_trace(
                trace_id=trace_id,
                output_data={"error": str(e)},
                verdict=Verdict.ERROR,
                score=0.0,
                error=str(e),
            )
        
        return VerifyResponse(
            verdict=Verdict.ERROR,
            score=0.0,
            reason=f"Verification error: {str(e)}",
            trace_id=trace_id,
            metrics=[],
            latency_ms=latency_ms,
        )


@app.post(
    "/v1/verify/batch",
    response_model=BatchVerifyResponse,
    tags=["Verification"],
    summary="Batch verify multiple LLM outputs",
)
async def verify_batch(request: BatchVerifyRequest) -> BatchVerifyResponse:
    """
    Verify multiple LLM outputs in a single request.
    
    Useful for CI/CD pipelines or bulk evaluation scenarios.
    Maximum batch size: 100 items.
    """
    start_time = time.perf_counter()
    results: list[VerifyResponse] = []
    
    for item in request.items:
        result = await verify(item)
        results.append(result)
    
    total_latency_ms = (time.perf_counter() - start_time) * 1000
    
    passed = sum(1 for r in results if r.verdict == Verdict.PASS)
    failed = sum(1 for r in results if r.verdict == Verdict.FAIL)
    errors = sum(1 for r in results if r.verdict == Verdict.ERROR)
    avg_score = sum(r.score for r in results) / len(results) if results else 0.0
    
    return BatchVerifyResponse(
        results=results,
        total_items=len(results),
        passed_count=passed,
        failed_count=failed,
        error_count=errors,
        avg_score=avg_score,
        total_latency_ms=total_latency_ms,
    )


# =============================================================================
# Metrics Endpoint (for debugging)
# =============================================================================

@app.get(
    "/v1/metrics",
    tags=["Observability"],
    summary="Get current metrics snapshot",
)
async def get_metrics() -> dict:
    """
    Get a snapshot of current verification metrics.
    
    This is for debugging - production monitoring should use Prometheus/Grafana.
    """
    if not metrics_exporter:
        return {"message": "Metrics disabled"}
    
    return metrics_exporter.get_snapshot()


# =============================================================================
# User Feedback Endpoint (ציון משוב משתמשים)
# =============================================================================

# In-memory feedback store (replace with persistent storage in production)
_feedback_store: dict[str, list[dict]] = {}


@app.post(
    "/v1/feedback",
    response_model=UserFeedbackResponse,
    tags=["Feedback"],
    summary="Submit user feedback",
    responses={
        200: {"description": "Feedback recorded"},
        404: {"model": ErrorResponse, "description": "Trace not found"},
    },
)
async def submit_feedback(request: UserFeedbackRequest) -> UserFeedbackResponse:
    """
    Submit user feedback for a verification trace.
    
    Implements ציון משוב משתמשים (User Feedback Score) from RAG @ Discount spec.
    
    **Use Cases:**
    - Thumbs up/down on LLM responses
    - Collect user ratings (1-5 stars)
    - Gather text comments for improvement
    
    **Request:**
    - `trace_id`: The verification trace to provide feedback for
    - `feedback_type`: thumbs_up, thumbs_down, rating, or comment
    - `rating`: (optional) 1-5 if feedback_type is rating
    - `comment`: (optional) Text comment
    
    **Response:**
    - `success`: Whether feedback was recorded
    - `feedback_id`: Unique ID for this feedback
    """
    trace_id_str = str(request.trace_id)
    
    # Store feedback
    if trace_id_str not in _feedback_store:
        _feedback_store[trace_id_str] = []
    
    feedback_entry = {
        "feedback_type": request.feedback_type.value,
        "rating": request.rating,
        "comment": request.comment,
        "metadata": request.metadata,
    }
    _feedback_store[trace_id_str].append(feedback_entry)
    
    logger.info(
        "User feedback recorded",
        trace_id=trace_id_str,
        feedback_type=request.feedback_type.value,
        rating=request.rating,
    )
    
    # Record metric
    if metrics_exporter:
        metrics_exporter.record_feedback(request.feedback_type.value)
    
    # Link to trace if tracer is active
    if tracer:
        await tracer.add_feedback(
            trace_id=request.trace_id,
            feedback=feedback_entry,
        )
    
    return UserFeedbackResponse(
        success=True,
        trace_id=request.trace_id,
    )


@app.get(
    "/v1/feedback/stats",
    tags=["Feedback"],
    summary="Get feedback statistics",
)
async def get_feedback_stats() -> dict:
    """
    Get aggregated feedback statistics.
    """
    total_traces = len(_feedback_store)
    total_feedback = sum(len(fb) for fb in _feedback_store.values())
    
    thumbs_up = 0
    thumbs_down = 0
    ratings = []
    
    for feedbacks in _feedback_store.values():
        for fb in feedbacks:
            if fb["feedback_type"] == "thumbs_up":
                thumbs_up += 1
            elif fb["feedback_type"] == "thumbs_down":
                thumbs_down += 1
            elif fb["feedback_type"] == "rating" and fb.get("rating"):
                ratings.append(fb["rating"])
    
    avg_rating = sum(ratings) / len(ratings) if ratings else None
    
    return {
        "total_traces_with_feedback": total_traces,
        "total_feedback_count": total_feedback,
        "thumbs_up_count": thumbs_up,
        "thumbs_down_count": thumbs_down,
        "thumbs_up_rate": thumbs_up / (thumbs_up + thumbs_down) if (thumbs_up + thumbs_down) > 0 else None,
        "average_rating": avg_rating,
        "total_ratings": len(ratings),
    }


@app.get(
    "/v1/feedback/{trace_id}",
    tags=["Feedback"],
    summary="Get feedback for a trace",
)
async def get_feedback(trace_id: str) -> dict:
    """
    Retrieve all feedback submitted for a specific trace.
    """
    if trace_id not in _feedback_store:
        return {"trace_id": trace_id, "feedback": []}
    
    return {
        "trace_id": trace_id,
        "feedback": _feedback_store[trace_id],
        "count": len(_feedback_store[trace_id]),
    }


# =============================================================================
# Guardrails Endpoints (הצלחת אנונימיזציה + בדיקת הזרקות)
# =============================================================================

@app.post(
    "/v1/anonymize",
    tags=["Guardrails"],
    summary="Anonymize PII in text",
)
async def anonymize_text_endpoint(text: str) -> dict:
    """
    Anonymize Personally Identifiable Information (PII) in text.
    
    Implements הצלחת אנונימיזציה (Anonymization Success) from RAG @ Discount spec.
    
    **Supported PII types:**
    - Email addresses
    - Phone numbers
    - Social Security Numbers
    - Credit card numbers
    - Israeli ID numbers
    - IP addresses
    - Dates of birth
    
    **Request:**
    - `text`: Text to anonymize
    
    **Response:**
    - `anonymized_text`: Text with PII masked
    - `pii_found`: Whether any PII was detected
    - `pii_count`: Number of PII instances
    - `pii_types`: Types of PII found
    """
    if not guardrails:
        from app.guardrails import PIIDetector
        detector = PIIDetector()
        anonymized, matches = detector.anonymize(text)
    else:
        anonymized, matches = guardrails.anonymize(text)
    
    return {
        "anonymized_text": anonymized,
        "pii_found": len(matches) > 0,
        "pii_count": len(matches),
        "pii_types": list(set(m.pii_type.value for m in matches)),
        "matches": [
            {
                "type": m.pii_type.value,
                "position": m.start,
                "masked_as": m.masked,
            }
            for m in matches
        ],
    }


@app.post(
    "/v1/check-injection",
    tags=["Guardrails"],
    summary="Check for prompt injection",
)
async def check_injection_endpoint(text: str) -> dict:
    """
    Check text for prompt injection attempts.
    
    Implements בדיקת הזרקות (Injection Detection) from RAG @ Discount spec.
    
    **Detection patterns:**
    - Prompt injection attempts
    - Jailbreak language
    - Role-play attacks
    - Instruction override attempts
    
    **Request:**
    - `text`: Text to check for injections
    
    **Response:**
    - `safe`: Whether text is safe (no injections)
    - `injection_detected`: Whether injection was detected
    - `issues`: List of detected issues
    - `score`: Safety score (1.0 = safe)
    """
    if not guardrails:
        from app.guardrails import InjectionDetector
        detector = InjectionDetector()
        result = detector.check(text)
    else:
        result = guardrails.injection_detector.check(text) if guardrails.injection_detector else None
    
    if not result:
        return {"safe": True, "injection_detected": False, "issues": [], "score": 1.0}
    
    return {
        "safe": result.passed,
        "injection_detected": not result.passed,
        "issues": result.issues,
        "score": result.score,
        "details": result.details,
    }


@app.post(
    "/v1/check-safety",
    tags=["Guardrails"],
    summary="Run all safety checks",
)
async def check_safety_endpoint(text: str) -> dict:
    """
    Run comprehensive safety checks on text.
    
    Combines:
    - PII detection
    - Injection detection
    - Policy violation checks
    
    **Response:**
    - `safe`: Whether text passes all checks
    - `triggered`: List of triggered guardrails
    - `details`: Detailed results per check
    """
    if not guardrails:
        return {"safe": True, "triggered": [], "details": {}}
    
    results = guardrails.check_all(text)
    triggered = [name for name, result in results.items() if not result.passed]
    
    return {
        "safe": len(triggered) == 0,
        "triggered": triggered,
        "details": {
            name: {
                "passed": result.passed,
                "score": result.score,
                "issues": result.issues,
            }
            for name, result in results.items()
        },
    }

