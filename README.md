# rag-quality-tester
This project evaulate RAG system as blackbox, 

## Testing

### Configuration
there are ground-truth-questions `tests/config/ground-truth-questions.yml`
that has sturcture:
```yaml
question-id-1:
  question: "the actual question"
  realAnswer: "the real ground-truth answer"

question-id-2:
  question: "the actual question 2"
  realAnswer: "the real ground-truth answer2"

# etc...
```

There are endpoint configuration at `tests/config/endpoints.yml` for now there is dummy as stub confuration for simulation of request of the endpoint
General structure:
```yaml
endpoints:
  dummy:
    type: dummy
    config:
      questions:
        - question: "What is the capital of France?"
          answer: "Paris"
        - question: "What is 2 + 2?"
          answer: "4"
```

### Workflow

1. get the question with answer from question repository `testQuestion = self.questionRepository.get_question("question-id-1")`

2. get answer from endpoint `endpoint_answer = self.ep.query(testQuestion)`

3. assert by evaluate from KPI `kpi_evaluation = SimpleTextMatchKPI().evaluate(testQuestion, endpoint_answer)`

#### Full example
```python
import unittest

from src.kpi import SimpleTextMatchKPI
from src.endpoint import EndpointRepository
from src.questionRepository import YamlQuestionRepository


class TestEndpointLocal(unittest.TestCase):
    def setUp(self):
        self.ep_repo = EndpointRepository("tests/config/endpoints.yml")
        self.ep = self.ep_repo.get_endpoint("dummy")
        self.questionRepository = YamlQuestionRepository("tests/config/ground-truth-questions.yml")


    def test_simple_text_match(self):

        testQuestion = self.questionRepository.get_question("quest-paris")
        
        endpoint_answer = self.ep.query(testQuestion)

        kpi = SimpleTextMatchKPI()

        kpi_evaluation = kpi.evaluate(testQuestion, endpoint_answer)

        self.assertEqual(kpi_evaluation.is_answer_passed, True)


```
### Running tests
run `uv run python -m pytest`
or 
run `PYTHONPATH=. uv run pytest`

## Todo
- [ ] convert to rest the poc
- [ ] add rest endpoint
- [ ] add kpi