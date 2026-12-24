"""Compare the tracked runs, best cross-validation error first."""
import mlflow

from realestate import config

mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
runs = mlflow.search_runs(experiment_names=[config.EXPERIMENT], order_by=["metrics.cv_mae ASC"])
columns = ["tags.mlflow.runName", "metrics.cv_mae", "metrics.r2", "metrics.mae",
           "metrics.avg_error_pct", "params.train_rows", "params.data_version"]
print(runs.reindex(columns=columns).head(12).to_string(index=False))
