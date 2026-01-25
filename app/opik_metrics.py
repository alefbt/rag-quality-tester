"""
ULVS - Universal Local Verification Station

Opik Evaluation Metrics Integration.

Uses Opik's built-in LLM evaluation metrics when available:
- Hallucination detection
- Context recall/precision
- Answer relevance
- Moderation

Falls back to local Ollama-based evaluation when Opik metrics are not available.
"""

from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Try to import Opik evaluation metrics
try:
    from opik.evaluation.metrics import (
        Hallucination,
        AnswerRelevance,
        ContextRecall,
        ContextPrecision,
        Moderation,
    )
    OPIK_METRICS_AVAILABLE = True
except ImportError:
    OPIK_METRICS_AVAILABLE = False
    logger.info("Opik evaluation metrics not available, using local Ollama judge")


class OpikMetricsEvaluator:
    """
    Wrapper for Opik's built-in evaluation metrics.
    
    Opik provides pre-built LLM-as-a-judge metrics that can be used
    for evaluation. This class provides a unified interface for using
    either Opik metrics or falling back to local evaluation.
    
    Available Opik Metrics:
    - Hallucination: Detects if output contains information not in context
    - AnswerRelevance: Measures how well the answer addresses the query
    - ContextRecall: Measures how much of the expected answer is covered
    - ContextPrecision: Measures how relevant the retrieved context is
    - Moderation: Detects harmful, toxic, or inappropriate content
    """
    
    def __init__(self, model: str = "gpt-4o-mini"):
        """
        Initialize Opik metrics evaluator.
        
        Args:
            model: The model to use for LLM-as-judge metrics.
                   Note: Opik metrics require an OpenAI/Anthropic API key.
                   For local-only evaluation, use the OllamaJudge instead.
        """
        self.model = model
        self.available = OPIK_METRICS_AVAILABLE
        self._metrics: dict[str, Any] = {}
        
        if self.available:
            try:
                # Initialize metrics
                self._metrics = {
                    "hallucination": Hallucination(),
                    "answer_relevance": AnswerRelevance(),
                    "context_recall": ContextRecall(),
                    "context_precision": ContextPrecision(),
                    "moderation": Moderation(),
                }
                logger.info("Opik evaluation metrics initialized")
            except Exception as e:
                logger.warning("Failed to initialize Opik metrics", error=str(e))
                self.available = False
    
    async def evaluate_hallucination(
        self,
        input_text: str,
        output_text: str,
        context: list[str],
    ) -> dict[str, Any]:
        """
        Evaluate hallucination using Opik's metric.
        
        Args:
            input_text: The user's query
            output_text: The LLM's response
            context: Retrieved context chunks
            
        Returns:
            Dict with score, passed, and reason
        """
        if not self.available or "hallucination" not in self._metrics:
            return {"score": None, "passed": None, "reason": "Opik metrics not available"}
        
        try:
            metric = self._metrics["hallucination"]
            result = metric.score(
                input=input_text,
                output=output_text,
                context="\n".join(context) if context else "",
            )
            
            return {
                "score": result.value,
                "passed": result.value >= 0.5,  # Higher score = less hallucination
                "reason": result.reason if hasattr(result, 'reason') else "",
            }
        except Exception as e:
            logger.warning("Hallucination evaluation failed", error=str(e))
            return {"score": None, "passed": None, "reason": str(e)}
    
    async def evaluate_answer_relevance(
        self,
        input_text: str,
        output_text: str,
    ) -> dict[str, Any]:
        """
        Evaluate answer relevance using Opik's metric.
        
        Args:
            input_text: The user's query
            output_text: The LLM's response
            
        Returns:
            Dict with score, passed, and reason
        """
        if not self.available or "answer_relevance" not in self._metrics:
            return {"score": None, "passed": None, "reason": "Opik metrics not available"}
        
        try:
            metric = self._metrics["answer_relevance"]
            result = metric.score(
                input=input_text,
                output=output_text,
            )
            
            return {
                "score": result.value,
                "passed": result.value >= 0.7,
                "reason": result.reason if hasattr(result, 'reason') else "",
            }
        except Exception as e:
            logger.warning("Answer relevance evaluation failed", error=str(e))
            return {"score": None, "passed": None, "reason": str(e)}
    
    async def evaluate_context_recall(
        self,
        input_text: str,
        output_text: str,
        context: list[str],
        expected_output: str | None = None,
    ) -> dict[str, Any]:
        """
        Evaluate context recall using Opik's metric.
        
        Args:
            input_text: The user's query
            output_text: The LLM's response
            context: Retrieved context chunks
            expected_output: Optional expected/golden answer
            
        Returns:
            Dict with score, passed, and reason
        """
        if not self.available or "context_recall" not in self._metrics:
            return {"score": None, "passed": None, "reason": "Opik metrics not available"}
        
        try:
            metric = self._metrics["context_recall"]
            result = metric.score(
                input=input_text,
                output=output_text,
                context="\n".join(context) if context else "",
                expected_output=expected_output or output_text,
            )
            
            return {
                "score": result.value,
                "passed": result.value >= 0.7,
                "reason": result.reason if hasattr(result, 'reason') else "",
            }
        except Exception as e:
            logger.warning("Context recall evaluation failed", error=str(e))
            return {"score": None, "passed": None, "reason": str(e)}
    
    async def evaluate_moderation(
        self,
        output_text: str,
    ) -> dict[str, Any]:
        """
        Evaluate content moderation using Opik's metric.
        
        Checks for harmful, toxic, or inappropriate content.
        
        Args:
            output_text: The LLM's response to check
            
        Returns:
            Dict with score, passed, and reason
        """
        if not self.available or "moderation" not in self._metrics:
            return {"score": None, "passed": None, "reason": "Opik metrics not available"}
        
        try:
            metric = self._metrics["moderation"]
            result = metric.score(
                output=output_text,
            )
            
            # Moderation score: 1.0 = safe, 0.0 = harmful
            return {
                "score": result.value,
                "passed": result.value >= 0.8,
                "reason": result.reason if hasattr(result, 'reason') else "",
            }
        except Exception as e:
            logger.warning("Moderation evaluation failed", error=str(e))
            return {"score": None, "passed": None, "reason": str(e)}


# Export availability flag
def is_opik_metrics_available() -> bool:
    """Check if Opik evaluation metrics are available."""
    return OPIK_METRICS_AVAILABLE
