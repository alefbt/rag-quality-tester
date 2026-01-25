from abc import ABC
from src.ragTests.SymanticTests import SemanticTest


class QuestionRepository(ABC):
    def get_question(self, question_id: str) -> SemanticTest:
        raise NotImplementedError()
