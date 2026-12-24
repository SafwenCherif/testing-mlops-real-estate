"""FastAPI service: /health, /predict, /model, /metrics."""
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import mlflow.sklearn
import pandas as pd
from fastapi import BackgroundTasks, FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field

log = logging.getLogger("api")
BAKED = Path(__file__).parent / "model"

REQUESTS = Counter("api_requests_total", "HTTP requests", ["path", "status"])
LATENCY = Histogram("api_request_seconds", "Request duration", ["path"])
PRICES = Histogram("predicted_price_tnd", "Predicted prices",
                   buckets=[1e5, 2e5, 3e5, 4e5, 5e5, 7.5e5, 1e6, 2e6, 5e6])
MODEL_VERSION = Gauge("model_version", "Version of the served model")
MODEL_R2 = Gauge("model_test_r2", "Test R2 of the served model")


def load_model(app):
    """MODEL_URI may be a registry URI or a folder; the baked folder is the fallback."""
    uri = os.getenv("MODEL_URI", str(BAKED))
    try:
        app.state.model = mlflow.sklearn.load_model(uri)
    except Exception:
        if not uri.startswith("models:") or os.getenv("MODEL_FALLBACK", "1") != "1":
            raise
        log.exception("cannot load %s, using the model baked into the image", uri)
        uri = str(BAKED)
        app.state.model = mlflow.sklearn.load_model(uri)
    metadata_file = BAKED / "metadata.json"
    app.state.info = {"model_uri": uri}
    if uri.startswith("models:") and "@" in uri:
        from mlflow.tracking import MlflowClient

        name, alias = uri.removeprefix("models:/").split("@")
        version = int(MlflowClient().get_model_version_by_alias(name, alias).version)
        app.state.info.update(source="registry", version=version)
        MODEL_VERSION.set(version)
    elif metadata_file.exists():
        app.state.info.update(json.loads(metadata_file.read_text()))
        MODEL_VERSION.set(app.state.info.get("version", 0))
        MODEL_R2.set(app.state.info.get("metrics", {}).get("r2", 0))


@asynccontextmanager
async def lifespan(app):
    load_model(app)
    yield


app = FastAPI(title="Tunisian apartment price API", version="1.0.0", lifespan=lifespan)


class Apartment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: str = Field(min_length=2, max_length=60, examples=["La Marsa"])
    neighborhood: str | None = Field(None, max_length=80)
    area_m2: float = Field(ge=15, le=1000, examples=[110])
    bedrooms: int = Field(ge=0, le=10, examples=[2])
    bathrooms: int = Field(ge=0, le=10, examples=[1])
    rooms: int | None = Field(None, ge=1, le=20)
    floor: int | None = Field(None, ge=0, le=30)
    condition: Literal["good", "new_never_occupied", "new_project", "new_construction",
                       "finished", "under_construction", "needs_renovation"] | None = None
    standing: Literal["budget", "normal", "high"] | None = None
    elevator: bool = False
    parking: bool = False
    air_conditioning: bool = False
    security: bool = False
    pool: bool = False
    garden: bool = False
    terrace: bool = False
    sea_view: bool = False

    def to_frame(self):
        return pd.DataFrame([{
            "City": self.city.strip(), "Neighborhood": self.neighborhood,
            "LotArea": self.area_m2, "Bedroom": self.bedrooms, "FullBath": self.bathrooms,
            "TotRmsAbvGrd": self.rooms, "FloorNumber": self.floor,
            "PropertyCondition": self.condition, "Standing": self.standing,
            "IsHighStanding": int(self.standing == "high"), "HasElevator": int(self.elevator),
            "HasGarage": int(self.parking), "CentralAir": int(self.air_conditioning),
            "HasSecurity": int(self.security), "HasPool": int(self.pool),
            "HasGarden": int(self.garden), "HasTerrace": int(self.terrace),
            "SeaView": int(self.sea_view), "lat": None, "lon": None,
        }])


def record(apartment, price):
    """Keep predictions for monitoring; never fail a request because of the database."""
    if not os.getenv("DATABASE_URL"):
        return
    try:
        from sqlalchemy import create_engine

        row = {**apartment.model_dump(), "predicted_price": price,
               "created_at": datetime.now(timezone.utc).replace(tzinfo=None)}
        frame = pd.DataFrame([row]).astype({"rooms": "float", "floor": "float"})
        engine = create_engine(os.environ["DATABASE_URL"])
        try:
            frame.to_sql("predictions", engine, if_exists="append", index=False)
        except Exception:  # two first requests can both try to create the table
            frame.to_sql("predictions", engine, if_exists="append", index=False)
    except Exception:
        log.exception("prediction not recorded")


@app.middleware("http")
async def measure(request: Request, call_next):
    path = request.url.path if request.url.path in {"/health", "/predict", "/model", "/reload"} else "other"
    with LATENCY.labels(path).time():
        response = await call_next(request)
    REQUESTS.labels(path, response.status_code).inc()
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/model")
def model_info(request: Request):
    return request.app.state.info


@app.post("/reload")
def reload(request: Request):
    """Pick up a newly promoted champion without restarting (MODEL_URI is not user input)."""
    load_model(request.app)
    return request.app.state.info


@app.post("/predict")
def predict(apartment: Apartment, request: Request, tasks: BackgroundTasks):
    price = round(float(request.app.state.model.predict(apartment.to_frame())[0]), -2)
    PRICES.observe(price)
    tasks.add_task(record, apartment, price)
    return {"predicted_price_tnd": price}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
