"""Settings, all overridable with environment variables (no secrets in code)."""
import os
from pathlib import Path

ROOT = Path(os.getenv("PROJECT_ROOT", Path.cwd()))
DATA_DIR = ROOT / "data"
SNAPSHOT = DATA_DIR / "listings.csv"          # versioned by DVC
METRICS_FILE = DATA_DIR / "metrics.json"
# exported champion, baked into the image
MODEL_DIR = Path(os.getenv("MODEL_DIR", ROOT / "api" / "model"))

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'realestate.db'}")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT / 'mlflow.db'}")
EXPERIMENT = os.getenv("MLFLOW_EXPERIMENT", "tunisian-apartment")
MODEL_NAME = os.getenv("MODEL_NAME", "TunisianRealEstate")
ALIAS = "champion"
