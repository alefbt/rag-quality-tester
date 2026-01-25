"""
ULVS - Universal Local Verification Station

Prometheus metrics exporter.

Pushes verification metrics to Prometheus Pushgateway for monitoring:
- Pass/Fail rates
- Latency distribution
- Score histograms
- Error counts

These metrics enable drift detection and operational monitoring.
"""

import time
from threading import Lock
from typing import Any

import httpx
import structlog
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    push_to_gateway,
)

from app.schemas import Verdict

logger = structlog.get_logger(__name__)


class MetricsExporter:
    """
    Prometheus metrics exporter for ULVS.
    
    Tracks verification outcomes and pushes to Pushgateway for
    Prometheus to scrape. Enables real-time monitoring and alerting.
    
    Metrics exposed:
    - ulvs_verifications_total: Total verifications by verdict
    - ulvs_verification_latency_seconds: Latency histogram
    - ulvs_verification_score: Score histogram
    - ulvs_errors_total: Total errors
    - ulvs_pass_rate: Current pass rate (for drift detection)
    """
    
    def __init__(
        self,
        pushgateway_url: str = "http://localhost:9091",
        job_name: str = "ulvs",
        push_interval: float = 10.0,
    ) -> None:
        """
        Initialize the metrics exporter.
        
        Args:
            pushgateway_url: Prometheus Pushgateway URL
            job_name: Job name for Prometheus
            push_interval: How often to push metrics (seconds)
        """
        self.pushgateway_url = pushgateway_url.rstrip("/")
        self.job_name = job_name
        self.push_interval = push_interval
        
        # Thread safety for counters
        self._lock = Lock()
        
        # Create custom registry (don't pollute default)
        self.registry = CollectorRegistry()
        
        # Define metrics
        self.verifications_total = Counter(
            "ulvs_verifications_total",
            "Total number of verifications",
            ["verdict"],
            registry=self.registry,
        )
        
        self.latency_histogram = Histogram(
            "ulvs_verification_latency_seconds",
            "Verification latency in seconds",
            buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0],
            registry=self.registry,
        )
        
        self.score_histogram = Histogram(
            "ulvs_verification_score",
            "Verification scores",
            buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
            registry=self.registry,
        )
        
        self.errors_total = Counter(
            "ulvs_errors_total",
            "Total number of errors",
            registry=self.registry,
        )
        
        # Feedback metrics (ציון משוב משתמשים)
        self.feedback_total = Counter(
            "ulvs_feedback_total",
            "Total feedback submissions by type",
            ["feedback_type"],
            registry=self.registry,
        )
        
        self.thumbs_up_rate_gauge = Gauge(
            "ulvs_thumbs_up_rate",
            "Current thumbs-up rate (rolling window)",
            registry=self.registry,
        )
        
        # Internal tracking for thumbs up/down
        self._recent_thumbs: list[bool] = []  # True = up, False = down
        self._thumbs_window_size = 100
        
        # Gauge for current pass rate (rolling window)
        self.pass_rate_gauge = Gauge(
            "ulvs_pass_rate",
            "Current pass rate (rolling window)",
            registry=self.registry,
        )
        
        # Internal tracking for pass rate calculation
        self._recent_results: list[bool] = []
        self._window_size = 100  # Last 100 verifications
        
        self._last_push = 0.0
        
        logger.info(
            "MetricsExporter initialized",
            pushgateway=self.pushgateway_url,
            job=self.job_name,
        )
    
    def record_verification(
        self,
        verdict: Verdict,
        score: float,
        latency_ms: float,
    ) -> None:
        """
        Record a verification result.
        
        Args:
            verdict: PASS, FAIL, or ERROR
            score: Aggregate score (0-1)
            latency_ms: Verification latency in milliseconds
        """
        with self._lock:
            # Record counts by verdict
            self.verifications_total.labels(verdict=verdict.value).inc()
            
            # Record latency (convert to seconds)
            self.latency_histogram.observe(latency_ms / 1000)
            
            # Record score
            self.score_histogram.observe(score)
            
            # Update pass rate window
            is_pass = verdict == Verdict.PASS
            self._recent_results.append(is_pass)
            if len(self._recent_results) > self._window_size:
                self._recent_results.pop(0)
            
            # Update pass rate gauge
            if self._recent_results:
                pass_rate = sum(self._recent_results) / len(self._recent_results)
                self.pass_rate_gauge.set(pass_rate)
        
        # Push to gateway (rate limited)
        self._maybe_push()
    
    def record_error(self) -> None:
        """Record an error."""
        with self._lock:
            self.errors_total.inc()
        
        self._maybe_push()
    
    def record_feedback(self, feedback_type: str) -> None:
        """
        Record user feedback.
        
        Args:
            feedback_type: Type of feedback (thumbs_up, thumbs_down, rating, comment)
        """
        with self._lock:
            self.feedback_total.labels(feedback_type=feedback_type).inc()
            
            # Track thumbs up/down for rate calculation
            if feedback_type == "thumbs_up":
                self._recent_thumbs.append(True)
            elif feedback_type == "thumbs_down":
                self._recent_thumbs.append(False)
            
            # Maintain window size
            if len(self._recent_thumbs) > self._thumbs_window_size:
                self._recent_thumbs.pop(0)
            
            # Update thumbs up rate gauge
            if self._recent_thumbs:
                thumbs_up_rate = sum(self._recent_thumbs) / len(self._recent_thumbs)
                self.thumbs_up_rate_gauge.set(thumbs_up_rate)
        
        self._maybe_push()
    
    def _maybe_push(self) -> None:
        """Push to gateway if enough time has passed."""
        now = time.time()
        if now - self._last_push < self.push_interval:
            return
        
        self._last_push = now
        self._push_metrics()
    
    def _push_metrics(self) -> None:
        """Push metrics to Prometheus Pushgateway."""
        try:
            push_to_gateway(
                self.pushgateway_url,
                job=self.job_name,
                registry=self.registry,
            )
            logger.debug("Metrics pushed to gateway")
        except Exception as e:
            logger.warning("Failed to push metrics", error=str(e))
    
    def get_snapshot(self) -> dict[str, Any]:
        """
        Get a snapshot of current metrics.
        
        Returns:
            Dictionary with current metric values
        """
        with self._lock:
            # Use internal tracking for accurate counts
            total = len(self._recent_results)
            passed = sum(1 for r in self._recent_results if r)
            failed = sum(1 for r in self._recent_results if not r)
            
            pass_rate = passed / total if total > 0 else 0.0
            
            return {
                "total_verifications": total,
                "passed": passed,
                "failed": failed,
                "errors": 0,  # Errors are tracked separately
                "pass_rate": round(pass_rate, 4),
                "pass_rate_window": round(pass_rate, 4),
                "window_size": total,
            }
    
    def force_push(self) -> None:
        """Force an immediate push to the gateway."""
        self._push_metrics()
