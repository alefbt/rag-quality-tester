from src.endpoint import Endpoint
from src.tests.SymanticTests import SemanticTestResult, SemanticTest
from src.kpi.KPI import KPI

def run_test(ep: Endpoint, t :SemanticTest, k: KPI) -> SemanticTestResult:
    ans = ep.query(t)
    return k.evaluate(t, ans)