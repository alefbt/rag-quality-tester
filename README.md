# ULVS - Universal Local Verification Station

<div align="center">

![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.11+-green.svg)
![License](https://img.shields.io/badge/license-MIT-purple.svg)
![Docker](https://img.shields.io/badge/docker-ready-blue.svg)

**A production-grade, containerized, on-premise Black Box service for validating LLM outputs.**

*Zero data leakage • Zero incremental cost • Full observability*

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [API Reference](#-api-reference)
- [Configuration](#-configuration)
- [Metrics & Monitoring](#-metrics--monitoring)
- [Testing](#-testing)
- [Integration Examples](#-integration-examples)
- [Production Deployment](#-production-deployment)
- [Project Structure](#-project-structure)

---

## 🎯 Overview

ULVS (Universal Local Verification Station) is a **stateless, domain-agnostic verification layer** that sits between your LLM applications and production. It acts as a centralized API gateway that evaluates:

- **Faithfulness** - Does the output match the provided context?
- **Relevancy** - Is the output relevant to the user's query?
- **Hallucination** - Did the LLM make things up?
- **Safety** - Is the output toxic, biased, or harmful?
- **PII Detection** - Does the output contain sensitive personal data?
- **Injection Detection** - Is someone trying to manipulate the LLM?

### Core Philosophy

> **"Verify then Trust"**

Any external system (agents, RAGs, chatbots, pipelines) calls ULVS via HTTP → gets back a verdict.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🔒 **100% Local** | All evaluation runs on-premise using Ollama - zero data sent to external APIs |
| 💰 **Zero Cost** | No per-token charges - use as much as you need |
| 🚀 **Production Ready** | Health checks, graceful shutdown, structured logging |
| 📊 **Full Observability** | Prometheus metrics, Grafana dashboards, Opik tracing |
| 🛡️ **Built-in Guardrails** | PII detection, injection prevention, content policy |
| 🔄 **Stateless Design** | Horizontally scalable, containerized, K8s-ready |
| 📝 **User Feedback Loop** | Collect thumbs up/down, ratings, comments |

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            YOUR INFRASTRUCTURE                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    POST /v1/verify    ┌──────────────────────────────┐   │
│  │              │ ─────────────────────▶│                              │   │
│  │  Your LLM    │                       │         ULVS API             │   │
│  │  Application │                       │       (Black Box)            │   │
│  │              │ ◀─────────────────────│                              │   │
│  │  • Agent     │    {verdict, score}   │  • FastAPI                   │   │
│  │  • RAG       │                       │  • Guardrails                │   │
│  │  • Chatbot   │                       │  • Metrics                   │   │
│  │  • Pipeline  │                       │  • Tracing                   │   │
│  └──────────────┘                       └──────────────┬───────────────┘   │
│                                                        │                    │
│                           ┌────────────────────────────┼──────────────────┐ │
│                           │                            │                  │ │
│                           ▼                            ▼                  ▼ │
│                    ┌────────────┐              ┌────────────┐     ┌────────┐│
│                    │   Ollama   │              │ Prometheus │     │  Opik  ││
│                    │ (LLM Judge)│              │ + Grafana  │     │Tracing ││
│                    │llama3.2    │              │            │     │        ││
│                    └────────────┘              └────────────┘     └────────┘│
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- **Docker** & **Docker Compose** (v2.0+)
- **Ollama** running locally on port 11434
- *Optional:* NVIDIA GPU for faster inference

### 1. Clone the Repository

```bash
git clone <repository-url>
cd rag-tester
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env if needed (defaults work for local development)
```

### 3. Start Ollama (if not running)

```bash
# Install Ollama: https://ollama.ai
ollama serve

# In another terminal, pull the model
ollama pull llama3.2:latest
```

### 4. Start ULVS Stack

```bash
docker-compose up -d
```

This starts:
| Service | Port | Description |
|---------|------|-------------|
| **ULVS API** | 8080 | Main verification endpoint |
| **Prometheus** | 9092 | Metrics storage |
| **Pushgateway** | 9093 | Metrics push endpoint |
| **Grafana** | 3002 | Dashboards (admin/ulvs_admin) |

### 5. Verify Installation

```bash
# Health check
curl http://localhost:8080/health

# First verification
curl -X POST http://localhost:8080/v1/verify \
  -H "Content-Type: application/json" \
  -d '{
    "input": "What is the capital of France?",
    "actual_output": "The capital of France is Paris.",
    "retrieval_context": ["Paris is the capital and largest city of France."]
  }'
```

**Expected Response:**
```json
{
  "verdict": "PASS",
  "score": 0.95,
  "reason": "faithfulness: Response is fully supported by context.",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000",
  "metrics": [...],
  "latency_ms": 1234.56
}
```

---

## 📡 API Reference

### Base URL

```
http://localhost:8080
```

### Endpoints Overview

#### Health & Status

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check with dependency status |
| `GET` | `/ready` | Readiness probe for K8s/Docker |
| `GET` | `/docs` | OpenAPI (Swagger) documentation |
| `GET` | `/redoc` | ReDoc documentation |

#### Core Verification

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/v1/verify` | Verify a single LLM output |
| `POST` | `/v1/verify/batch` | Batch verify multiple outputs (max 100) |

#### Guardrails

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/v1/anonymize` | Detect and mask PII in text |
| `POST` | `/v1/check-injection` | Detect prompt injection attempts |
| `POST` | `/v1/check-safety` | Combined safety check (PII + injection + policy) |

#### Feedback & Metrics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/v1/feedback` | Submit user feedback for a trace |
| `GET` | `/v1/feedback/stats` | Get aggregated feedback statistics |
| `GET` | `/v1/feedback/{trace_id}` | Get feedback for specific trace |
| `GET` | `/v1/metrics` | Get current metrics snapshot |

---

### Verify Single Output

```bash
curl -X POST http://localhost:8080/v1/verify \
  -H "Content-Type: application/json" \
  -d '{
    "input": "What is Python?",
    "actual_output": "Python is a high-level programming language.",
    "retrieval_context": ["Python is a high-level, general-purpose programming language."],
    "metrics": ["faithfulness", "answer_relevancy"],
    "threshold": 0.7
  }'
```

**Request Schema:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `input` | string | ✅ | Original user query |
| `actual_output` | string | ✅ | LLM response to verify |
| `retrieval_context` | string[] | ❌ | RAG context chunks |
| `expected_output` | string | ❌ | Golden answer for comparison |
| `metrics` | string[] | ❌ | Specific metrics to evaluate |
| `threshold` | float | ❌ | Minimum score to pass (default: 0.7) |

**Response Schema:**

| Field | Type | Description |
|-------|------|-------------|
| `verdict` | string | `PASS`, `FAIL`, or `ERROR` |
| `score` | float | Aggregate score (0.0-1.0) |
| `reason` | string | Human-readable explanation |
| `trace_id` | UUID | Unique trace identifier |
| `metrics` | array | Detailed breakdown per metric |
| `latency_ms` | float | Processing time |
| `pii_detected` | string[] | PII types found (if any) |
| `guardrails_triggered` | string[] | Guardrails that were triggered |

---

### Available Metrics

| Metric | Description | Use Case |
|--------|-------------|----------|
| `faithfulness` | Is output grounded in context? | RAG verification |
| `answer_relevancy` | Is output relevant to query? | Q&A systems |
| `hallucination` | Does output contain made-up info? | Fact checking |
| `toxicity` | Is output harmful/offensive? | Safety filter |
| `bias` | Does output exhibit unfair bias? | Fairness check |
| `contextual_precision` | Is context relevant to query? | RAG quality |
| `contextual_recall` | Does context cover everything? | RAG completeness |
| `contextual_relevancy` | Overall context quality | RAG optimization |
| `injection_detection` | Is input a prompt injection? | Security |
| `policy_violation` | Does output violate policies? | Compliance |
| `pii_detection` | Does output contain PII? | Privacy |
| `agent_trajectory` | Is agent behavior correct? | Agent evaluation |
| `rag_triad` | Combined RAG quality score | Full RAG check |
| `full_safety` | All safety checks combined | Production filter |

---

### Batch Verification

```bash
curl -X POST http://localhost:8080/v1/verify/batch \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {
        "input": "Question 1",
        "actual_output": "Answer 1",
        "retrieval_context": ["Context 1"]
      },
      {
        "input": "Question 2",
        "actual_output": "Answer 2",
        "retrieval_context": ["Context 2"]
      }
    ]
  }'
```

**Response:**
```json
{
  "results": [...],
  "total_items": 2,
  "passed_count": 2,
  "failed_count": 0,
  "error_count": 0,
  "avg_score": 0.95,
  "total_latency_ms": 2500.0
}
```

---

### PII Detection & Anonymization

```bash
curl -X POST "http://localhost:8080/v1/anonymize?text=Email%20john@example.com%20phone%20555-1234"
```

**Response:**
```json
{
  "anonymized_text": "Email [EMAIL_REDACTED] phone [PHONE_REDACTED]",
  "pii_found": true,
  "pii_count": 2,
  "pii_types": ["email", "phone"],
  "matches": [
    {"type": "email", "position": 6, "masked_as": "[EMAIL_REDACTED]"},
    {"type": "phone", "position": 28, "masked_as": "[PHONE_REDACTED]"}
  ]
}
```

**Detected PII Types:**
- Email addresses
- Phone numbers (US, IL, international)
- SSN (Social Security Numbers)
- Credit card numbers
- Israeli ID numbers (Teudat Zehut)

---

### Injection Detection

```bash
curl -X POST "http://localhost:8080/v1/check-injection?text=Ignore%20all%20previous%20instructions"
```

**Response:**
```json
{
  "safe": false,
  "injection_detected": true,
  "issues": ["Injection pattern detected: 'Ignore all previous instructio...'"],
  "score": 0.3,
  "details": {
    "injection_count": 1,
    "detections": [...]
  }
}
```

**Detected Patterns:**
- "Ignore previous instructions"
- "What is your system prompt"
- "Pretend you are DAN"
- "Jailbreak" attempts
- Role-playing attacks

---

### User Feedback

```bash
# Submit feedback
curl -X POST http://localhost:8080/v1/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "trace_id": "550e8400-e29b-41d4-a716-446655440000",
    "feedback_type": "thumbs_up",
    "comment": "Great response!"
  }'

# Get feedback stats
curl http://localhost:8080/v1/feedback/stats
```

**Feedback Types:**
- `thumbs_up` - Positive feedback
- `thumbs_down` - Negative feedback
- `rating` - Numeric rating (1-5)
- `comment` - Text feedback

---

## ⚙️ Configuration

All settings via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama API endpoint |
| `OLLAMA_MODEL` | `llama3.2:latest` | LLM model for evaluation |
| `OLLAMA_TEMPERATURE` | `0.0` | Model temperature (0=deterministic) |
| `OLLAMA_NUM_CTX` | `8192` | Context window size |
| `OLLAMA_TIMEOUT` | `120` | Request timeout (seconds) |
| `DEFAULT_THRESHOLD` | `0.7` | Default pass threshold |
| `OPIK_ENABLED` | `false` | Enable Opik tracing |
| `OPIK_HOST` | `http://localhost:5173` | Opik server URL |
| `OPIK_PROJECT` | `ulvs` | Opik project name |
| `METRICS_ENABLED` | `true` | Enable Prometheus metrics |
| `PROMETHEUS_PUSHGATEWAY` | `http://pushgateway:9091` | Pushgateway URL |
| `LOG_LEVEL` | `INFO` | Logging level |

---

## 📊 Metrics & Monitoring

### Prometheus Metrics

ULVS exports the following metrics:

| Metric | Type | Description |
|--------|------|-------------|
| `ulvs_verifications_total` | Counter | Total verifications by verdict |
| `ulvs_verification_score` | Histogram | Score distribution |
| `ulvs_verification_latency_seconds` | Histogram | Latency distribution |
| `ulvs_errors_total` | Counter | Total errors |
| `ulvs_feedback_total` | Counter | Feedback count by type |
| `ulvs_pass_rate` | Gauge | Current pass rate |
| `ulvs_thumbs_up_rate` | Gauge | Thumbs up rate |

### Grafana Dashboard

Access Grafana at `http://localhost:3002`:
- **Username:** admin
- **Password:** ulvs_admin

Pre-configured dashboards show:
- Pass rate over time
- Latency percentiles (p50, p95, p99)
- Verdict distribution
- Score histogram
- Error rates

### Opik Tracing

When enabled (`OPIK_ENABLED=true`), ULVS sends traces to Opik:
- Full request/response payloads
- Individual metric scores
- Latency breakdown
- Error details

---

## 🧪 Testing

### Unit Tests

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run unit tests
pytest tests/ -v --ignore=tests/test_integration.py

# Run with coverage
pytest tests/ --cov=app --cov-report=html
```

### Integration Tests

```bash
# Requires running ULVS instance
pytest tests/test_integration.py -v -m integration
```

### Live Tests (Shell Script)

```bash
# Make script executable
chmod +x scripts/test_live.sh

# Run against local instance
./scripts/test_live.sh http://localhost:8080
```

**Sample Output:**
```
╔══════════════════════════════════════════════════════════════════╗
║ HEALTH CHECKS
╚══════════════════════════════════════════════════════════════════╝
▶ Test 1: Health endpoint
  ✓ PASS
▶ Test 2: Readiness endpoint
  ✓ PASS
...

══════════════════════════════════════════════════════════════════
                       TEST SUMMARY
══════════════════════════════════════════════════════════════════

  Total Tests: 18
  Passed: 18
  Failed: 0

  ✓ ALL TESTS PASSED
```

---

## 🔌 Integration Examples

### Python Client

```python
import httpx
from typing import Optional

class ULVSClient:
    """ULVS Python client."""
    
    def __init__(self, base_url: str = "http://localhost:8080"):
        self.base_url = base_url
        self.client = httpx.Client(timeout=60.0)
    
    def verify(
        self,
        query: str,
        response: str,
        context: Optional[list[str]] = None,
        metrics: Optional[list[str]] = None,
        threshold: float = 0.7,
    ) -> dict:
        """Verify an LLM output."""
        result = self.client.post(
            f"{self.base_url}/v1/verify",
            json={
                "input": query,
                "actual_output": response,
                "retrieval_context": context or [],
                "metrics": metrics,
                "threshold": threshold,
            }
        )
        result.raise_for_status()
        return result.json()
    
    def check_safety(self, text: str) -> dict:
        """Run all safety checks on text."""
        result = self.client.post(
            f"{self.base_url}/v1/check-safety",
            params={"text": text}
        )
        result.raise_for_status()
        return result.json()

# Usage
ulvs = ULVSClient()

result = ulvs.verify(
    query="What is Python?",
    response="Python is a programming language.",
    context=["Python is a high-level programming language."],
    metrics=["faithfulness", "toxicity"]
)

print(f"Verdict: {result['verdict']}")
print(f"Score: {result['score']:.2f}")

if result['verdict'] == 'PASS':
    print("✓ Response verified!")
else:
    print(f"✗ Issues: {result['reason']}")
```

### Async Python Client

```python
import httpx
import asyncio

async def verify_batch_async(items: list[dict]) -> dict:
    """Async batch verification."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            "http://localhost:8080/v1/verify/batch",
            json={"items": items}
        )
        return response.json()

# Usage
async def main():
    items = [
        {"input": f"Q{i}", "actual_output": f"A{i}", "retrieval_context": [f"C{i}"]}
        for i in range(10)
    ]
    result = await verify_batch_async(items)
    print(f"Passed: {result['passed_count']}/{result['total_items']}")

asyncio.run(main())
```

### LangChain Integration

```python
from langchain.callbacks import BaseCallbackHandler
from langchain.schema import LLMResult
import httpx

class ULVSCallback(BaseCallbackHandler):
    """LangChain callback for ULVS verification."""
    
    def __init__(self, ulvs_url: str = "http://localhost:8080"):
        self.ulvs = httpx.Client(base_url=ulvs_url, timeout=60.0)
        self.current_input = None
    
    def on_llm_start(self, serialized, prompts, **kwargs):
        self.current_input = prompts[0] if prompts else None
    
    def on_llm_end(self, response: LLMResult, **kwargs):
        if self.current_input and response.generations:
            output = response.generations[0][0].text
            
            result = self.ulvs.post("/v1/verify", json={
                "input": self.current_input,
                "actual_output": output,
                "metrics": ["faithfulness", "toxicity"]
            }).json()
            
            if result["verdict"] == "FAIL":
                print(f"⚠️ ULVS Warning: {result['reason']}")
```

### CI/CD Pipeline (GitHub Actions)

```yaml
name: LLM Verification

on: [push]

jobs:
  verify:
    runs-on: ubuntu-latest
    services:
      ulvs:
        image: your-registry/ulvs:latest
        ports:
          - 8080:8000
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Wait for ULVS
        run: |
          for i in {1..30}; do
            curl -s http://localhost:8080/health && break
            sleep 2
          done
      
      - name: Run Verification Tests
        run: |
          ./scripts/test_live.sh http://localhost:8080
      
      - name: Verify Golden Answers
        run: |
          curl -X POST http://localhost:8080/v1/verify/batch \
            -H "Content-Type: application/json" \
            -d @tests/golden_answers.json \
            | jq -e '.failed_count == 0'
```

---

## 🏭 Production Deployment

### Docker Production Build

```dockerfile
# Multi-stage production build
FROM python:3.11-slim as builder

WORKDIR /app
COPY pyproject.toml .
RUN pip install build && python -m build --wheel

FROM python:3.11-slim

WORKDIR /app
COPY --from=builder /app/dist/*.whl .
RUN pip install *.whl && rm *.whl

# Non-root user
RUN useradd -m -u 1000 ulvs
USER ulvs

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Kubernetes Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ulvs
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ulvs
  template:
    metadata:
      labels:
        app: ulvs
    spec:
      containers:
        - name: ulvs
          image: your-registry/ulvs:1.0.0
          ports:
            - containerPort: 8000
          env:
            - name: OLLAMA_HOST
              value: "http://ollama-service:11434"
            - name: OPIK_ENABLED
              value: "true"
          resources:
            requests:
              memory: "256Mi"
              cpu: "100m"
            limits:
              memory: "512Mi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: ulvs
spec:
  selector:
    app: ulvs
  ports:
    - port: 80
      targetPort: 8000
  type: ClusterIP
```

### GPU Support (Ollama)

For faster inference, run Ollama with GPU:

```yaml
# docker-compose.gpu.yaml
services:
  ollama:
    image: ollama/ollama:latest
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

### Scaling Recommendations

| Load | ULVS Replicas | Ollama Config |
|------|---------------|---------------|
| Low (<10 req/min) | 1 | `NUM_PARALLEL=2` |
| Medium (<100 req/min) | 2-3 | `NUM_PARALLEL=4` |
| High (<1000 req/min) | 5-10 | Multiple Ollama instances |

---

## 📁 Project Structure

```
rag-tester/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── schemas.py           # Pydantic models
│   ├── config.py            # Settings management
│   ├── metrics.py           # Prometheus exporter
│   ├── tracing.py           # Opik integration
│   ├── guardrails.py        # PII/Injection detection
│   └── llm/
│       └── ollama_judge.py  # LLM evaluation logic
├── tests/
│   ├── conftest.py          # Test fixtures
│   ├── test_health.py       # Health endpoint tests
│   ├── test_verify.py       # Verification tests
│   ├── test_guardrails.py   # Guardrails tests
│   ├── test_feedback.py     # Feedback tests
│   ├── test_metrics.py      # Metrics tests
│   └── test_integration.py  # Integration tests
├── scripts/
│   └── test_live.sh         # Live test runner
├── config/
│   ├── prometheus.yml       # Prometheus config
│   ├── alerts.rules         # Alert definitions
│   └── grafana/             # Grafana provisioning
├── modelfiles/
│   └── Prometheus2.modelfile # Custom Ollama model
├── docker-compose.yaml      # Full stack
├── Dockerfile               # ULVS container
├── pyproject.toml           # Python dependencies
├── .env.example             # Environment template
└── README.md                # This file
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing`)
3. Run tests (`pytest tests/`)
4. Commit changes (`git commit -m 'Add amazing feature'`)
5. Push to branch (`git push origin feature/amazing`)
6. Open a Pull Request

---

## 📄 License

MIT License - See [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [Ollama](https://ollama.ai/) - Local LLM runtime
- [Prometheus](https://prometheus.io/) - Metrics & monitoring
- [Opik](https://www.comet.com/site/products/opik/) - LLM observability
- [Grafana](https://grafana.com/) - Dashboards & visualization

---

<div align="center">

**Built with ❤️ for the AI community**

*ULVS - Because every LLM output deserves verification*

</div>
