"""Train the candidates, track them in MLflow, promote a champion, export it."""
import json
import logging
import shutil
import tempfile
from pathlib import Path

import mlflow
import mlflow.sklearn
import numpy as np
from mlflow.tracking import MlflowClient
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import make_scorer, mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, cross_val_score

from . import config, db, versioning
from .features import build_model, clean, is_test

log = logging.getLogger(__name__)
CODE = str(Path(__file__).parent)
# Given explicitly: letting MLflow infer them reloads every model and costs minutes per run.
PIP_REQUIREMENTS = ["numpy==1.26.4", "pandas==2.2.3", "scikit-learn==1.5.2", "mlflow>=3.1,<4",
                    "cloudpickle"]


def log_mae(true, predicted):
    """MAE on log1p(price): the one metric used to select, compare and promote models."""
    return float(mean_absolute_error(np.log1p(true), np.log1p(np.clip(predicted, 0, None))))


SCORING = make_scorer(log_mae, greater_is_better=False)


def candidates():
    return {
        "Ridge_Baseline": (build_model(Ridge(alpha=1.0)), None),
        "Ridge_Tuned": (build_model(Ridge()), {"regressor__model__alpha": [0.3, 1, 3, 10, 30]}),
        "RandomForest": (build_model(RandomForestRegressor(
            n_estimators=100, min_samples_leaf=3, random_state=42, n_jobs=-1)), None),
        "GradientBoosting": (build_model(GradientBoostingRegressor(random_state=42)), None),
    }


def evaluate(model, X, y):
    """Metrics on log1p(price), comparable with last year's."""
    true, predicted = np.log1p(y), np.log1p(np.clip(model.predict(X), 0, None))
    mae = float(mean_absolute_error(true, predicted))
    return {"r2": float(r2_score(true, predicted)),
            "rmse": float(np.sqrt(mean_squared_error(true, predicted))),
            "mae": mae, "avg_error_pct": float(np.expm1(mae) * 100)}


def champion_model():
    try:
        return mlflow.sklearn.load_model(f"models:/{config.MODEL_NAME}@{config.ALIAS}")
    except Exception as exc:
        log.info("no loadable champion yet (%s)", type(exc).__name__)
        return None


def train(eng=None, data=None, min_gain=0.0005):
    """Return a summary; `data` overrides the database (used by CI on the sample)."""
    data = clean(data) if data is not None else db.read("clean_listings", eng)
    if data.empty:
        raise RuntimeError("no clean data: run the transform step first")
    test = is_test(data)
    X, y = data.drop(columns=["SalePrice"]), data["SalePrice"]
    X_train, X_test, y_train, y_test = X[~test], X[test], y[~test], y[test]

    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    mlflow.set_experiment(config.EXPERIMENT)
    data_version = versioning.pointer_hash() or "unversioned"
    results = []
    for name, (model, grid) in candidates().items():
        with mlflow.start_run(run_name=name) as run:
            if grid:
                search = GridSearchCV(model, grid, cv=5, scoring=SCORING, n_jobs=-1).fit(X_train, y_train)
                model, cv_mae = search.best_estimator_, -search.best_score_
                mlflow.log_params(search.best_params_)
            else:
                cv_mae = -cross_val_score(model, X_train, y_train, cv=5, scoring=SCORING, n_jobs=-1).mean()
                model.fit(X_train, y_train)
            metrics = evaluate(model, X_test, y_test)
            mlflow.log_params({"model_type": name, "train_rows": len(X_train),
                               "test_rows": len(X_test), "data_version": data_version})
            mlflow.log_metrics({**metrics, "cv_mae": float(cv_mae)})
            mlflow.sklearn.log_model(model, name="model", code_paths=[CODE],
                                     serialization_format="cloudpickle",
                                     pip_requirements=PIP_REQUIREMENTS)
            with tempfile.TemporaryDirectory() as tmp:  # reference data for drift detection
                X_train.to_csv(Path(tmp) / "reference.csv", index=False)
                mlflow.log_artifact(str(Path(tmp) / "reference.csv"))
            results.append((cv_mae, name, run.info.run_id, metrics))
            log.info("%-17s cv_mae=%.4f test r2=%.4f mae=%.4f", name, cv_mae,
                     metrics["r2"], metrics["mae"])

    # Selection uses cross-validation on the training set, never the test set.
    _, name, run_id, metrics = min(results)
    previous = champion_model()
    # Champion and challenger are compared on the same, current test set.
    previous_mae = evaluate(previous, X_test, y_test)["mae"] if previous is not None else None
    promoted = previous_mae is None or metrics["mae"] < previous_mae - min_gain

    version = mlflow.register_model(f"runs:/{run_id}/model", config.MODEL_NAME).version
    client = MlflowClient()
    if promoted:
        client.set_registered_model_alias(config.MODEL_NAME, config.ALIAS, version)
    log.info("%s v%s: mae=%.4f, champion mae=%s -> %s", name, version, metrics["mae"],
             previous_mae, "PROMOTED" if promoted else "champion kept")

    summary = {"best_model": name, "version": int(version), "promoted": promoted,
               "champion_mae_before": previous_mae, "rows": len(data),
               "data_version": data_version, **metrics}
    config.METRICS_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.METRICS_FILE.write_text(json.dumps(summary, indent=2))
    return summary


def export(target=None):
    """Copy the champion (model, reference data, metadata) to api/model for the image."""
    target = Path(target or config.MODEL_DIR)
    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    client = MlflowClient()
    version = client.get_model_version_by_alias(config.MODEL_NAME, config.ALIAS)
    run = client.get_run(version.run_id)
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    mlflow.artifacts.download_artifacts(f"models:/{config.MODEL_NAME}/{version.version}",
                                        dst_path=str(target))
    mlflow.artifacts.download_artifacts(f"runs:/{version.run_id}/reference.csv",
                                        dst_path=str(target))
    mlmodel = target / "MLmodel"  # drop the local folder path: this file is committed
    lines = mlmodel.read_text().splitlines(keepends=True)
    mlmodel.write_text("".join(x for x in lines if not x.startswith("artifact_path:")))
    metadata = {"version": int(version.version), "model": run.data.params.get("model_type"),
                "data_version": run.data.params.get("data_version"),
                "metrics": run.data.metrics}
    (target / "metadata.json").write_text(json.dumps(metadata, indent=2))
    log.info("champion v%s exported to %s", version.version, target)
    return metadata
