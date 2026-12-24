from pathlib import Path

import mlflow.sklearn
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

import realestate
from realestate.features import build_model, clean

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample():
    return pd.read_csv(FIXTURES / "sample.csv")


@pytest.fixture(scope="session")
def model_dir(sample, tmp_path_factory):
    """A throwaway model trained on the sample: it is never published."""
    data = clean(sample)
    model = build_model(Ridge()).fit(data.drop(columns=["SalePrice"]), data["SalePrice"])
    path = tmp_path_factory.mktemp("models") / "model"
    mlflow.sklearn.save_model(model, str(path), serialization_format="cloudpickle",
                              pip_requirements=["scikit-learn==1.5.2"],
                              code_paths=[str(Path(realestate.__file__).parent)])
    return path
