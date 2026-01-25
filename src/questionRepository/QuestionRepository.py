from abc import ABC
from src.ragTests.SemanticTests import SemanticTest


class QuestionRepository(ABC):
    def get_question(self, question_id: str) -> SemanticTest:
        raise NotImplementedError()
