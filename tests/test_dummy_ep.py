from pathlib import Path
import unittest
from typing import cast

from src.kpi import SimpleTextMatchKPI
from src.endpoint import Endpoint, EndpointRepository
from src.questionRepository import YamlQuestionRepository


class TestEndpointLocal(unittest.TestCase):
    def setUp(self):
        self.ep_repo = EndpointRepository(Path("tests/config/endpoints.yml"))
        self.endpoint = cast(Endpoint, self.ep_repo.get_endpoint("dummy"))
        self.questionRepository = YamlQuestionRepository(
            Path("tests/config/ground-truth-questions.yml")
        )

    def test_simple_text_match(self):
        # Get test question and endpoint
        testQuestion = self.questionRepository.get_question("quest-paris")

        # Get endpoint answer
        endpoint_answer = self.endpoint.query(testQuestion)

        # Evaluate KPI
        kpi = SimpleTextMatchKPI()
        kpi_evaluation = kpi.evaluate(testQuestion, endpoint_answer)

        # Assert the KPI evaluation result
        self.assertEqual(kpi_evaluation.is_answer_passed, True)
        self.assertGreaterEqual(kpi_evaluation.score, 0.8)


if __name__ == "__main__":
    unittest.main()
