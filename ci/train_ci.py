"""CI smoke training on the small committed sample. The model is thrown away."""
from pathlib import Path

import pandas as pd
from sklearn.linear_model import Ridge

from realestate.features import build_model, clean, is_test
from realestate.training import evaluate

data = clean(pd.read_csv(Path(__file__).parents[1] / "tests" / "fixtures" / "sample.csv"))
test = is_test(data)
X, y = data.drop(columns=["SalePrice"]), data["SalePrice"]
metrics = evaluate(build_model(Ridge()).fit(X[~test], y[~test]), X[test], y[test])
print({k: round(v, 3) for k, v in metrics.items()})
assert metrics["r2"] > 0.3, "training is broken: R2 is far below what the sample allows"
