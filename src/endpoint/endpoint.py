from abc import ABC as abs
from abc import ABC

import yaml
from src.ragTests import SemanticTest, SemanticTestEndpointAnswer


class Endpoint(ABC):
    def query(self, test: SemanticTest) -> SemanticTestEndpointAnswer:
        raise NotImplementedError()

class DummyEndpoint(Endpoint):
    def __init__(self, config):
        self.config = config

    def query(self, test: SemanticTest) -> SemanticTestEndpointAnswer:

        questions = self.config.get("questions", [])
        answer = None

        for q in questions:
            if q["question"] == test.question:
                answer = q["answer"]
                break

        return SemanticTestEndpointAnswer(
            test=test,
            endpointAnswer=answer
        )
    
class EndpointRepository:
    def __init__(self, config_file_path):
        self.endpoints = {}
        self._load_from_config_file(config_file_path)

    def _load_from_config_file(self, config_file_path):
        # read yml file and load endpoints
        
        with open(config_file_path, 'r') as file:
            config = yaml.safe_load(file)
            
        for name, endpoint_config in config['endpoints'].items():
            self.endpoints[name] = self._create_endpoint(endpoint_config)

    def get_endpoint(self, name) -> Endpoint:
        return self.endpoints.get(name)
    
    def _create_endpoint(self, endpoint_config):
        # Create an endpoint instance based on the configuration
        endpoint_type = endpoint_config['type']
        if endpoint_type == 'dummy':
            return DummyEndpoint(endpoint_config['config'])
        # Add more endpoint types as needed
        raise ValueError(f"Unknown endpoint type: {endpoint_type}")