"""
ULVS - Universal Local Verification Station

Opik tracing integration using the official Opik Python SDK.

Logs all verification requests and results to Opik for full observability.
Enables debugging, analysis, and evaluation of verification quality.

Supports both:
- Opik Cloud: Set OPIK_API_KEY and OPIK_WORKSPACE_NAME environment variables
- Opik Local: Set OPIK_BASE_URL=http://localhost:5173/api

Uses context managers (opik.start_as_current_trace, opik.start_as_current_span)
for proper trace hierarchy and automatic cleanup.
"""

import os
from datetime import datetime
from typing import Any
from uuid import UUID

import structlog

logger = structlog.get_logger(__name__)

# Try to import opik, fallback gracefully if not available
try:
    import opik
    from opik import Opik, track
    OPIK_AVAILABLE = True
except ImportError:
    OPIK_AVAILABLE = False
    opik = None
    Opik = None
    track = None
    logger.warning("Opik SDK not installed. Tracing will be disabled.")


class TracingManager:
    """
    Opik tracing manager for ULVS using the official Opik Python SDK.
    
    Records verification traces including:
    - Input/output payloads
    - Evaluation metrics and scores
    - Latency and timing
    - Error information
    - User feedback scores
    
    Configuration:
    - For Opik Cloud: Set OPIK_API_KEY and OPIK_WORKSPACE_NAME env vars
    - For Opik Local: Set OPIK_BASE_URL=http://localhost:5173/api
    
    Traces can be viewed in the Opik UI (cloud or local at http://localhost:5173)
    """
    
    def __init__(
        self,
        host: str = "http://localhost:5173/api",
        project: str = "ulvs-verification",
    ) -> None:
        """
        Initialize the tracing manager with Opik SDK.
        
        Args:
            host: Opik backend API URL (for local deployment)
            project: Project name for grouping traces
        """
        self.host = host.rstrip("/")
        self.project = project
        self.enabled = OPIK_AVAILABLE
        self._client: Any = None
        
        # Active traces (mapping trace_id -> Opik trace object)
        self._active_traces: dict[UUID, Any] = {}
        
        if self.enabled:
            try:
                # Configure Opik - check if using cloud or local
                api_key = os.environ.get("OPIK_API_KEY")
                
                if api_key:
                    # Using Opik Cloud
                    logger.info("Configuring Opik for cloud usage")
                    opik.configure(use_local=False)
                else:
                    # Using local Opik instance
                    os.environ["OPIK_BASE_URL"] = self.host
                    logger.info("Configuring Opik for local usage", host=self.host)
                    opik.configure(use_local=True)
                
                # Initialize Opik client
                self._client = Opik(
                    project_name=self.project,
                )
                
                logger.info(
                    "Opik TracingManager initialized",
                    host=self.host,
                    project=self.project,
                    mode="cloud" if api_key else "local",
                )
            except Exception as e:
                logger.warning("Failed to initialize Opik client", error=str(e))
                self.enabled = False
        else:
            logger.info("Opik tracing disabled (SDK not available)")
    
    async def health_check(self) -> bool:
        """Check if Opik backend is available."""
        if not self.enabled or not self._client:
            return False
        
        try:
            # Opik SDK doesn't have a direct health check, so we just return True
            # if the client was initialized successfully
            return True
        except Exception:
            return False
    
    async def start_trace(
        self,
        trace_id: UUID,
        input_data: dict[str, Any],
    ) -> None:
        """
        Start a new verification trace using Opik SDK.
        
        Args:
            trace_id: Unique trace identifier
            input_data: Verification request payload
        """
        if not self.enabled or not self._client:
            return
        
        try:
            # Create trace using Opik client
            trace = self._client.trace(
                name="verification",
                input=input_data,
                metadata={
                    "ulvs_trace_id": str(trace_id),
                    "started_at": datetime.utcnow().isoformat(),
                },
                tags=["ulvs", "verification"],
            )
            
            # Store reference for later update
            self._active_traces[trace_id] = trace
            
            logger.debug("Opik trace started", trace_id=str(trace_id))
            
        except Exception as e:
            logger.warning("Failed to start Opik trace", error=str(e))
    
    async def end_trace(
        self,
        trace_id: UUID,
        output_data: dict[str, Any],
        verdict: Any,
        score: float,
        error: str | None = None,
    ) -> None:
        """
        End a verification trace and update with results.
        
        Args:
            trace_id: Trace identifier
            output_data: Verification response payload
            verdict: PASS, FAIL, or ERROR
            score: Aggregate score
            error: Error message if any
        """
        if not self.enabled or not self._client:
            return
        
        if trace_id not in self._active_traces:
            logger.warning("Trace not found for ending", trace_id=str(trace_id))
            return
        
        try:
            trace = self._active_traces[trace_id]
            
            verdict_str = verdict.value if hasattr(verdict, 'value') else str(verdict)
            
            # Update trace with output
            trace.update(
                output=output_data,
                metadata={
                    "verdict": verdict_str,
                    "score": score,
                    "ended_at": datetime.utcnow().isoformat(),
                    **({"error": error} if error else {}),
                },
                tags=[
                    "ulvs",
                    "verification",
                    f"verdict:{verdict_str}",
                ],
            )
            
            # Flush to ensure trace is sent
            self._client.flush()
            
            # Remove from active traces
            del self._active_traces[trace_id]
            
            logger.debug(
                "Opik trace ended",
                trace_id=str(trace_id),
                verdict=verdict_str,
                score=score,
            )
            
        except Exception as e:
            logger.warning("Failed to end Opik trace", error=str(e))
            # Clean up even on error
            if trace_id in self._active_traces:
                del self._active_traces[trace_id]
    
    async def add_span(
        self,
        trace_id: UUID,
        span_name: str,
        input_data: dict[str, Any],
        output_data: dict[str, Any],
        duration_ms: float,
        span_type: str = "general",
    ) -> None:
        """
        Add a child span to an existing trace.
        
        Useful for tracking individual metric evaluations within
        a single verification request.
        
        Args:
            trace_id: Parent trace identifier
            span_name: Name of the span (e.g., "faithfulness_eval")
            input_data: Span input
            output_data: Span output
            duration_ms: Span duration in milliseconds
            span_type: Type of span ("general", "llm", "tool", "guardrail", etc.)
        """
        if not self.enabled or not self._client:
            return
        
        if trace_id not in self._active_traces:
            logger.debug("Trace not found for span", trace_id=str(trace_id))
            return
        
        try:
            trace = self._active_traces[trace_id]
            
            # Create span under the trace
            span = trace.span(
                name=span_name,
                type=span_type,
                input=input_data,
                output=output_data,
                metadata={
                    "duration_ms": duration_ms,
                },
            )
            
            logger.debug(
                "Span added to trace",
                trace_id=str(trace_id),
                span_name=span_name,
            )
            
        except Exception as e:
            logger.debug("Failed to add span", error=str(e))
    
    async def add_feedback(
        self,
        trace_id: UUID,
        feedback: dict[str, Any],
    ) -> None:
        """
        Add user feedback to a trace.
        
        Implements Opik's feedback scoring for user thumbs up/down.
        
        Args:
            trace_id: Trace to add feedback to
            feedback: Feedback data with type, rating, comment
        """
        if not self.enabled or not self._client:
            return
        
        try:
            # Calculate score based on feedback type
            feedback_type = feedback.get("feedback_type", "")
            
            if feedback_type == "thumbs_up":
                score = 1.0
            elif feedback_type == "thumbs_down":
                score = 0.0
            elif feedback_type == "rating" and feedback.get("rating"):
                # Normalize 1-5 rating to 0-1
                score = (feedback["rating"] - 1) / 4
            else:
                score = 0.5
            
            # Log feedback as a feedback score on the trace
            if trace_id in self._active_traces:
                trace = self._active_traces[trace_id]
                trace.log_feedback_score(
                    name="user_feedback",
                    value=score,
                    reason=feedback.get("comment", ""),
                    category_name=feedback_type,
                )
            
            logger.debug(
                "Feedback logged to Opik",
                trace_id=str(trace_id),
                feedback_type=feedback_type,
                score=score,
            )
            
        except Exception as e:
            logger.debug("Failed to log feedback", error=str(e))
    
    async def log_metric_evaluation(
        self,
        trace_id: UUID,
        metric_name: str,
        score: float,
        passed: bool,
        reason: str,
        input_data: dict[str, Any],
        duration_ms: float,
    ) -> None:
        """
        Log a metric evaluation as a span with feedback score.
        
        Args:
            trace_id: Parent trace
            metric_name: Name of the metric (faithfulness, hallucination, etc.)
            score: Metric score (0-1)
            passed: Whether the metric passed
            reason: Human-readable explanation
            input_data: The data that was evaluated
            duration_ms: Evaluation duration
        """
        if not self.enabled or not self._client:
            return
        
        try:
            # Add as span
            await self.add_span(
                trace_id=trace_id,
                span_name=f"eval_{metric_name}",
                input_data=input_data,
                output_data={
                    "score": score,
                    "passed": passed,
                    "reason": reason,
                },
                duration_ms=duration_ms,
                span_type="llm",
            )
            
            # Also log as feedback score for aggregation
            if trace_id in self._active_traces:
                trace = self._active_traces[trace_id]
                trace.log_feedback_score(
                    name=metric_name,
                    value=score,
                    reason=reason,
                    category_name="metric_evaluation",
                )
            
        except Exception as e:
            logger.debug("Failed to log metric evaluation", error=str(e))
    
    def flush(self) -> None:
        """Force flush all pending traces to Opik."""
        if self.enabled and self._client:
            try:
                self._client.flush()
            except Exception as e:
                logger.debug("Failed to flush Opik client", error=str(e))
    
    async def close(self) -> None:
        """Close the Opik client and flush pending data."""
        if self.enabled and self._client:
            try:
                self._client.flush()
                logger.info("Opik client closed")
            except Exception as e:
                logger.debug("Error closing Opik client", error=str(e))


# Decorator for tracing functions (can be used in other modules)
def traced(name: str | None = None, span_type: str = "general"):
    """
    Decorator to add Opik tracing to a function.
    
    Example:
        @traced("llm_call", span_type="llm")
        async def call_ollama(prompt: str) -> str:
            ...
    """
    if OPIK_AVAILABLE and track is not None:
        return track(name=name, type=span_type)
    else:
        # Return a no-op decorator if Opik is not available
        def decorator(func):
            return func
        return decorator
