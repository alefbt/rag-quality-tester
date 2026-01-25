import unittest

from src.kpi import SimpleTextMatchKPI
from src.endpoint import EndpointRepository
from src.questionRepository import YamlQuestionRepository


class TestEndpointLocal(unittest.TestCase):
    def setUp(self):
        self.ep_repo = EndpointRepository("tests/config/endpoints.yml")
        self.questionRepository = YamlQuestionRepository("tests/config/ground-truth-questions.yml")


    def test_simple_text_match(self):

        testQuestion = self.questionRepository.get_question("quest-paris")
        ep = self.ep_repo.get_endpoint("dummy")

        endpoint_answer = ep.query(testQuestion)

        kpi = SimpleTextMatchKPI()

        kpi_evaluation = kpi.evaluate(testQuestion, endpoint_answer)

        self.assertEqual(kpi_evaluation.is_answer_passed, True)


if __name__ == "__main__":
    unittest.main()