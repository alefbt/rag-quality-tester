from dataclasses import dataclass
from typing import Optional


@dataclass
class SemanticTest:
    question: str
    realAnswer: str


@dataclass
class SemanticTestEndpointAnswer:
    test: SemanticTest
    endpointAnswer: Optional[str]


# @abs
# class KPI:
#     def evaluate(self, test: SemanticTest, endpointAnswer: SemanticTestEndpointAnswer) -> SemanticTestResult:
#         raise NotImplementedError()


@dataclass
class SemanticTestResult:
    test: SemanticTest
    is_answer_passed: bool
    score: float
    details: str
