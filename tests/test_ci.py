"""Checks on the champion that will actually be published in the image."""
import json

import pytest
from fastapi.testclient import TestClient

from api.app import BAKED, app

pytestmark = pytest.mark.skipif(not (BAKED / "MLmodel").exists(), reason="no exported model")


def test_exported_champion_is_good_enough():
    assert json.loads((BAKED / "metadata.json").read_text())["metrics"]["r2"] > 0.65


def test_exported_champion_answers(monkeypatch):
    monkeypatch.delenv("MODEL_URI", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(app) as client:
        response = client.post("/predict", json={"city": "La Marsa", "area_m2": 110,
                                                 "bedrooms": 2, "bathrooms": 1})
    assert response.status_code == 200 and response.json()["predicted_price_tnd"] > 40_000
