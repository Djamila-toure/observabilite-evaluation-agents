import pytest
from fastapi.testclient import TestClient

from app import app
from evaluate import evaluate


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)


def test_evaluation_passes():
    assert evaluate() == 1.0


def test_metrics_exposed():
    client = TestClient(app)
    client.post("/chat", json={"message": "horaire"})
    body = client.get("/metrics").text
    assert 'agent_requests_total{status="ok"}' in body
    assert "agent_cost_euros_total" in body
