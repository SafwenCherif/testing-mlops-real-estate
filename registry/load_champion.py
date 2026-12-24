"""Load the champion from the registry and price one apartment."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # for the api package

import mlflow
import mlflow.sklearn

from api.app import Apartment
from realestate import config

mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
model = mlflow.sklearn.load_model(f"models:/{config.MODEL_NAME}@{config.ALIAS}")
flat = Apartment(city="La Marsa", area_m2=110, bedrooms=2, bathrooms=1)
print(f"{model.predict(flat.to_frame())[0]:,.0f} TND")
