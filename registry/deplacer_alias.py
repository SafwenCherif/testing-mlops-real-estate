"""Move the champion alias by hand (rollback): python registry/deplacer_alias.py 1"""
import sys

import mlflow
from mlflow.tracking import MlflowClient

from realestate import config

mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
MlflowClient().set_registered_model_alias(config.MODEL_NAME, config.ALIAS, int(sys.argv[1]))
print(f"{config.MODEL_NAME}@{config.ALIAS} -> version {sys.argv[1]}")
