# rag-quality-tester
This project evaluates RAG systems as a blackbox.

## Setup

This project uses Python 3.12+ and \`uv\` for dependency management.

1. **Install Dependencies:**
   \`\`\`bash
   uv sync
   \`\`\`
2. **Activate Environment:**
   \`\`\`bash
   source .venv/bin/activate
   \`\`\`

## Testing

### Configuration

#### 1. Ground-Truth Questions (\`tests/config/ground-truth-questions.yml\`)
This file defines the questions and their expected real answers.

\`\`\`yaml
quest-paris:
  question: "What is the capital of France?"
  realAnswer: "Paris"

# etc...
\`\`\`

#### 2. Endpoint Configuration (\`tests/config/endpoints.yml\`)
This file defines the endpoints to be tested. The \`dummy\` endpoint serves as a stub for simulation.

\`\`\`yaml
endpoints:
  dummy:
    type: dummy
    config:
      questions:
        - question: "What is the capital of France?"
          answer: "Paris"
        - question: "What is 2 + 2?"
          answer: "4"
\`\`\`

### Workflow

The testing workflow involves three main steps:

1.  **Get the question** from the question repository:
    \`testQuestion = self.questionRepository.get_question("quest-paris")\`
2.  **Get the answer** from the configured endpoint:
    \`endpoint_answer = self.endpoint.query(testQuestion)\`
3.  **Evaluate the answer** using a Key Performance Indicator (KPI):
    \`kpi_evaluation = SimpleTextMatchKPI().evaluate(testQuestion, endpoint_answer)\`

#### Full Example (\`tests/test_dummy_ep.py\`)

This example demonstrates how to set up the test environment, query the dummy endpoint, and evaluate the result using \`SimpleTextMatchKPI\`.

\`\`\`python
import unittest
from pathlib import Path

from src.kpi import SimpleTextMatchKPI
from src.endpoint import EndpointRepository
from src.questionRepository import YamlQuestionRepository


class TestEndpointLocal(unittest.TestCase):
    def setUp(self):
        self.ep_repo = EndpointRepository(Path("tests/config/endpoints.yml"))
        self.endpoint = self.ep_repo.get_endpoint("dummy")
        self.questionRepository = YamlQuestionRepository(
            Path("tests/config/ground-truth-questions.yml")
        )

    def test_simple_text_match(self):
        
        testQuestion = self.questionRepository.get_question("quest-paris")
        
        endpoint_answer = self.endpoint.query(testQuestion)

        kpi = SimpleTextMatchKPI()

        kpi_evaluation = kpi.evaluate(testQuestion, endpoint_answer)

        self.assertEqual(kpi_evaluation.is_answer_passed, True)
        self.assertGreaterEqual(kpi_evaluation.score, 0.8)

\`\`\`

### Running Tests

Run all tests using \`pytest\` via \`uv run\`:

\`\`\`bash
uv run python -m pytest
# or
PYTHONPATH=. uv run pytest
\`\`\`