
from src.endpoint import EndpointRepository
from src.questionRepository import YamlQuestionRepository


if __name__ == "__main__":
    ep_repo = EndpointRepository()
    ep_repo.load_from_config_file("tests/config/endpoints.yml")

    questionRepository = YamlQuestionRepository("tests/config/questions.yml")
    testQuestion = questionRepository.get_question("quest-paris")

    ep = ep_repo.get_endpoint("dummy")
    ans = ep.query(testQuestion)

    print(ans)
