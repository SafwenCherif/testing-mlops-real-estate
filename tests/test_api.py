import pytest
from fastapi.testclient import TestClient

from api.app import app

FLAT = {"city": "La Marsa", "area_m2": 110, "bedrooms": 2, "bathrooms": 1}


@pytest.fixture
def client(model_dir, monkeypatch):
    monkeypatch.setenv("MODEL_URI", str(model_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(app) as client:
        yield client


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_predict(client):
    response = client.post("/predict", json=FLAT)
    assert response.status_code == 200
    assert 40_000 < response.json()["predicted_price_tnd"] < 6_000_000


@pytest.mark.parametrize("change", [{"area_m2": -5}, {"bedrooms": 40}, {"city": ""},
                                    {"condition": "nope"}, {"surprise": 1}])
def test_invalid_input_is_rejected(client, change):
    assert client.post("/predict", json={**FLAT, **change}).status_code == 422


def test_metrics(client):
    client.post("/predict", json=FLAT)
    assert "predicted_price_tnd_count" in client.get("/metrics").text
