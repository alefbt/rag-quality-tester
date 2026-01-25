
from abc import ABC

from src.ragTests import SemanticTest, SemanticTestEndpointAnswer, SemanticTestResult

class KPI(ABC):
    def evaluate(self, test: SemanticTest, endpointAnswer: SemanticTestEndpointAnswer) -> SemanticTestResult:
        raise NotImplementedError()

class SimpleTextMatchKPI(KPI):
    def evaluate(self, test: SemanticTest, endpointAnswer: SemanticTestEndpointAnswer) -> SemanticTestResult:
        score = 1.0 if test.realAnswer.strip().lower() == endpointAnswer.endpointAnswer.strip().lower() else 0.0
        details = "Exact match" if score == 1.0 else "No match"

        return SemanticTestResult(
            is_answer_passed=score == 1.0,
            test=test,
            score=score,
            details=details
        )