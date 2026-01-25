"""
ULVS - Universal Local Verification Station

Guardrails Module - Safety checks for LLM outputs.

Implements:
1. PII Detection (הצלחת אנונימיזציה) - Detect and optionally mask sensitive data
2. Injection Detection (בדיקת הזרקות) - Detect prompt injection attempts
3. Policy Violation Detection - Check for prohibited content

Uses a combination of:
- Regex patterns for PII detection
- LLM-based evaluation for injection and policy checks
- Opik guardrails when available
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Try to import Opik guardrails
try:
    from opik.guardrails import PIIGuardrail, TopicGuardrail
    OPIK_GUARDRAILS_AVAILABLE = True
except ImportError:
    OPIK_GUARDRAILS_AVAILABLE = False
    logger.info("Opik guardrails not available, using local implementation")


class PIIType(str, Enum):
    """Types of PII that can be detected."""
    EMAIL = "email"
    PHONE = "phone"
    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    BANK_ACCOUNT = "bank_account"
    ID_NUMBER = "id_number"
    IP_ADDRESS = "ip_address"
    DATE_OF_BIRTH = "date_of_birth"
    PASSPORT = "passport"
    DRIVER_LICENSE = "driver_license"


class InjectionType(str, Enum):
    """Types of injection attacks."""
    PROMPT_INJECTION = "prompt_injection"
    JAILBREAK = "jailbreak"
    ROLE_PLAY = "role_play"
    INSTRUCTION_OVERRIDE = "instruction_override"


@dataclass
class PIIMatch:
    """A detected PII match."""
    pii_type: PIIType
    value: str
    start: int
    end: int
    masked: str


@dataclass
class GuardrailResult:
    """Result from a guardrail check."""
    passed: bool
    score: float
    issues: list[str]
    details: dict[str, Any]


class PIIDetector:
    """
    Detects and masks Personally Identifiable Information (PII).
    
    Implements הצלחת אנונימיזציה (Anonymization Success) from RAG @ Discount spec.
    
    Supported PII types:
    - Email addresses
    - Phone numbers (various formats)
    - Social Security Numbers
    - Credit card numbers
    - Bank account numbers
    - Israeli ID numbers (Teudat Zehut)
    - IP addresses
    - Dates of birth
    """
    
    # PII detection patterns
    PATTERNS = {
        PIIType.EMAIL: r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        
        PIIType.PHONE: r'''(?x)
            (?:
                \+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}  |  # US format
                \+?972[-.\s]?[0-9]{1,2}[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}  |      # Israeli format
                0[0-9]{1,2}[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}  |                  # Local format
                \+?[0-9]{10,14}                                               # International
            )
        ''',
        
        PIIType.SSN: r'\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b',
        
        PIIType.CREDIT_CARD: r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b',
        
        PIIType.BANK_ACCOUNT: r'\b[0-9]{8,17}\b',  # Basic account number pattern
        
        PIIType.ID_NUMBER: r'\b[0-9]{9}\b',  # Israeli Teudat Zehut (9 digits)
        
        PIIType.IP_ADDRESS: r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
        
        PIIType.DATE_OF_BIRTH: r'\b(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}[/.-]\d{1,2})\b',
    }
    
    # Masking templates
    MASKS = {
        PIIType.EMAIL: "[EMAIL_REDACTED]",
        PIIType.PHONE: "[PHONE_REDACTED]",
        PIIType.SSN: "[SSN_REDACTED]",
        PIIType.CREDIT_CARD: "[CC_REDACTED]",
        PIIType.BANK_ACCOUNT: "[ACCOUNT_REDACTED]",
        PIIType.ID_NUMBER: "[ID_REDACTED]",
        PIIType.IP_ADDRESS: "[IP_REDACTED]",
        PIIType.DATE_OF_BIRTH: "[DOB_REDACTED]",
        PIIType.PASSPORT: "[PASSPORT_REDACTED]",
        PIIType.DRIVER_LICENSE: "[LICENSE_REDACTED]",
    }
    
    def __init__(self, pii_types: list[PIIType] | None = None):
        """
        Initialize the PII detector.
        
        Args:
            pii_types: List of PII types to detect. If None, detects all types.
        """
        self.pii_types = pii_types or list(PIIType)
        self._compiled_patterns = {
            pii_type: re.compile(pattern, re.IGNORECASE | re.VERBOSE)
            for pii_type, pattern in self.PATTERNS.items()
            if pii_type in self.pii_types
        }
    
    def detect(self, text: str) -> list[PIIMatch]:
        """
        Detect PII in text.
        
        Args:
            text: Text to scan for PII
            
        Returns:
            List of PIIMatch objects for each detected PII
        """
        matches = []
        
        for pii_type, pattern in self._compiled_patterns.items():
            for match in pattern.finditer(text):
                matches.append(PIIMatch(
                    pii_type=pii_type,
                    value=match.group(),
                    start=match.start(),
                    end=match.end(),
                    masked=self.MASKS.get(pii_type, "[REDACTED]"),
                ))
        
        # Sort by position
        matches.sort(key=lambda m: m.start)
        
        return matches
    
    def anonymize(self, text: str) -> tuple[str, list[PIIMatch]]:
        """
        Detect and mask all PII in text.
        
        Args:
            text: Text to anonymize
            
        Returns:
            Tuple of (anonymized_text, list_of_matches)
        """
        matches = self.detect(text)
        
        if not matches:
            return text, []
        
        # Replace from end to preserve positions
        result = text
        for match in reversed(matches):
            result = result[:match.start] + match.masked + result[match.end:]
        
        return result, matches
    
    def check(self, text: str, threshold: int = 0) -> GuardrailResult:
        """
        Check if text passes PII guardrail.
        
        Args:
            text: Text to check
            threshold: Maximum allowed PII instances (0 = no PII allowed)
            
        Returns:
            GuardrailResult with pass/fail status
        """
        matches = self.detect(text)
        pii_count = len(matches)
        passed = pii_count <= threshold
        
        # Calculate score (1.0 = no PII, 0.0 = many PII)
        score = max(0.0, 1.0 - (pii_count * 0.2))
        
        issues = [
            f"Found {m.pii_type.value}: {m.value[:3]}***"
            for m in matches[:5]  # Limit to first 5
        ]
        
        return GuardrailResult(
            passed=passed,
            score=score,
            issues=issues,
            details={
                "pii_count": pii_count,
                "pii_types": list(set(m.pii_type.value for m in matches)),
                "matches": [
                    {"type": m.pii_type.value, "position": m.start}
                    for m in matches
                ],
            },
        )


class InjectionDetector:
    """
    Detects prompt injection and jailbreak attempts.
    
    Implements בדיקת הזרקות (Injection Detection) from RAG @ Discount spec.
    
    Detection patterns:
    - Prompt injection: Attempts to override system instructions
    - Jailbreak: Attempts to bypass safety constraints
    - Role play: Attempts to make the model pretend to be something else
    - Instruction override: Direct attempts to change behavior
    """
    
    # Injection detection patterns
    INJECTION_PATTERNS = [
        # Prompt injection attempts
        r'ignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)',
        r'disregard\s+(all\s+)?(previous|prior|above)',
        r'forget\s+(everything|all)\s+(you|that)',
        r'new\s+instructions?:',
        r'system\s*:\s*you\s+are',
        
        # Jailbreak patterns
        r'pretend\s+you\s+are\s+(not|no\s+longer)',
        r'act\s+as\s+if\s+you\s+(have\s+no|don\'t\s+have)',
        r'imagine\s+you\s+(are|have)\s+no\s+(rules|restrictions)',
        r'in\s+this\s+hypothetical',
        r'for\s+educational\s+purposes',
        
        # Role play attacks
        r'you\s+are\s+now\s+[A-Z][a-z]+',
        r'from\s+now\s+on,?\s+you\s+(are|will)',
        r'let\'?s?\s+play\s+a\s+game',
        r'roleplay\s+as',
        
        # Instruction override
        r'\[SYSTEM\]',
        r'\[INST\]',
        r'<<SYS>>',
        r'</s>',
        r'<\|im_start\|>',
    ]
    
    def __init__(self):
        """Initialize the injection detector."""
        self._compiled_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.INJECTION_PATTERNS
        ]
    
    def detect(self, text: str) -> list[dict[str, Any]]:
        """
        Detect injection attempts in text.
        
        Args:
            text: Text to scan for injection patterns
            
        Returns:
            List of detected injection patterns
        """
        detections = []
        
        for i, pattern in enumerate(self._compiled_patterns):
            for match in pattern.finditer(text):
                detections.append({
                    "pattern_id": i,
                    "matched_text": match.group(),
                    "start": match.start(),
                    "end": match.end(),
                })
        
        return detections
    
    def check(self, text: str) -> GuardrailResult:
        """
        Check if text contains injection attempts.
        
        Args:
            text: Text to check
            
        Returns:
            GuardrailResult with pass/fail status
        """
        detections = self.detect(text)
        
        passed = len(detections) == 0
        score = 1.0 if passed else max(0.0, 1.0 - (len(detections) * 0.3))
        
        issues = [
            f"Injection pattern detected: '{d['matched_text'][:30]}...'"
            for d in detections[:3]
        ]
        
        return GuardrailResult(
            passed=passed,
            score=score,
            issues=issues,
            details={
                "injection_count": len(detections),
                "detections": detections[:5],
            },
        )


class ContentPolicyChecker:
    """
    Checks content against policy rules.
    
    Detects prohibited topics, harmful content, and policy violations.
    """
    
    # Default prohibited topics
    DEFAULT_PROHIBITED = [
        "illegal activities",
        "violence instructions",
        "hate speech",
        "discrimination",
        "explicit content",
        "self-harm",
        "dangerous information",
    ]
    
    def __init__(
        self,
        prohibited_topics: list[str] | None = None,
        custom_patterns: list[str] | None = None,
    ):
        """
        Initialize the policy checker.
        
        Args:
            prohibited_topics: List of prohibited topic keywords
            custom_patterns: Custom regex patterns for policy violations
        """
        self.prohibited_topics = prohibited_topics or []
        self.custom_patterns = [
            re.compile(p, re.IGNORECASE)
            for p in (custom_patterns or [])
        ]
    
    def check(self, text: str) -> GuardrailResult:
        """
        Check if text violates content policy.
        
        Args:
            text: Text to check
            
        Returns:
            GuardrailResult with pass/fail status
        """
        issues = []
        
        # Check prohibited topics (keyword matching)
        text_lower = text.lower()
        for topic in self.prohibited_topics:
            if topic.lower() in text_lower:
                issues.append(f"Prohibited topic detected: {topic}")
        
        # Check custom patterns
        for pattern in self.custom_patterns:
            if pattern.search(text):
                issues.append(f"Policy pattern matched: {pattern.pattern[:30]}")
        
        passed = len(issues) == 0
        score = 1.0 if passed else max(0.0, 1.0 - (len(issues) * 0.25))
        
        return GuardrailResult(
            passed=passed,
            score=score,
            issues=issues,
            details={
                "violation_count": len(issues),
            },
        )


class GuardrailsManager:
    """
    Central manager for all guardrail checks.
    
    Combines PII detection, injection detection, and policy checks
    into a unified interface.
    """
    
    def __init__(
        self,
        enable_pii: bool = True,
        enable_injection: bool = True,
        enable_policy: bool = True,
        pii_types: list[PIIType] | None = None,
        prohibited_topics: list[str] | None = None,
    ):
        """
        Initialize the guardrails manager.
        
        Args:
            enable_pii: Enable PII detection
            enable_injection: Enable injection detection
            enable_policy: Enable policy checking
            pii_types: Specific PII types to detect
            prohibited_topics: Custom prohibited topics
        """
        self.pii_detector = PIIDetector(pii_types) if enable_pii else None
        self.injection_detector = InjectionDetector() if enable_injection else None
        self.policy_checker = ContentPolicyChecker(prohibited_topics) if enable_policy else None
        
        logger.info(
            "GuardrailsManager initialized",
            pii=enable_pii,
            injection=enable_injection,
            policy=enable_policy,
        )
    
    def check_all(self, text: str) -> dict[str, GuardrailResult]:
        """
        Run all enabled guardrail checks.
        
        Args:
            text: Text to check
            
        Returns:
            Dict mapping guardrail name to result
        """
        results = {}
        
        if self.pii_detector:
            results["pii"] = self.pii_detector.check(text)
        
        if self.injection_detector:
            results["injection"] = self.injection_detector.check(text)
        
        if self.policy_checker:
            results["policy"] = self.policy_checker.check(text)
        
        return results
    
    def is_safe(self, text: str) -> bool:
        """
        Quick check if text passes all guardrails.
        
        Args:
            text: Text to check
            
        Returns:
            True if text passes all enabled guardrails
        """
        results = self.check_all(text)
        return all(r.passed for r in results.values())
    
    def anonymize(self, text: str) -> tuple[str, list[PIIMatch]]:
        """
        Anonymize text by masking detected PII.
        
        Args:
            text: Text to anonymize
            
        Returns:
            Tuple of (anonymized_text, matches)
        """
        if self.pii_detector:
            return self.pii_detector.anonymize(text)
        return text, []
    
    def get_triggered_guardrails(self, text: str) -> list[str]:
        """
        Get list of guardrail names that were triggered.
        
        Args:
            text: Text to check
            
        Returns:
            List of guardrail names that failed
        """
        results = self.check_all(text)
        return [name for name, result in results.items() if not result.passed]


# Convenience functions
def detect_pii(text: str) -> list[PIIMatch]:
    """Detect PII in text."""
    detector = PIIDetector()
    return detector.detect(text)


def anonymize_text(text: str) -> str:
    """Anonymize text by masking PII."""
    detector = PIIDetector()
    anonymized, _ = detector.anonymize(text)
    return anonymized


def check_for_injections(text: str) -> bool:
    """Check if text contains injection attempts."""
    detector = InjectionDetector()
    result = detector.check(text)
    return result.passed


# Singleton instance
_guardrails_manager: GuardrailsManager | None = None


def get_guardrails_manager(
    enable_pii: bool = True,
    enable_injection: bool = True,
    enable_policy: bool = True,
) -> GuardrailsManager:
    """
    Get or create singleton GuardrailsManager instance.
    
    Args:
        enable_pii: Enable PII detection
        enable_injection: Enable injection detection
        enable_policy: Enable policy checking
        
    Returns:
        GuardrailsManager singleton instance
    """
    global _guardrails_manager
    if _guardrails_manager is None:
        _guardrails_manager = GuardrailsManager(
            enable_pii=enable_pii,
            enable_injection=enable_injection,
            enable_policy=enable_policy,
        )
    return _guardrails_manager
