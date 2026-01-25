from pathlib import Path

import yaml

from .QuestionRepository import QuestionRepository
from src.ragTests.SymanticTests import SemanticTest

class YamlQuestionRepository(QuestionRepository):
    def __init__(self, config_file_path: Path):
        self.config_file_path = config_file_path
        
        # load questions from the YAML file
        
        with open(self.config_file_path, 'r') as file:
            self.questions = yaml.safe_load(file)

    def get_question(self, question_id: str) -> SemanticTest:
        question_data = self.questions.get(question_id, {})
        return SemanticTest(
            question=question_data.get("question", ""),
            realAnswer=question_data.get("realAnswer", "")
        )