"""Data drift with Alibi Detect: latest listings against the champion's training data."""
import logging
from datetime import datetime, timezone

import pandas as pd

from . import config, db

log = logging.getLogger(__name__)
NUMERIC = ["LotArea", "Bedroom", "FullBath", "FloorNumber"]
CATEGORICAL = ["City", "PropertyCondition", "Standing", "HasElevator", "HasPool", "HasGarage"]


def detect(reference, current, p_val=0.05):
    """Kolmogorov-Smirnov (numeric) and Chi-squared (categorical) tests, one per feature."""
    from alibi_detect.cd import TabularDrift

    ref, cur = pd.DataFrame(), pd.DataFrame()
    for column in NUMERIC:
        # a column that is entirely empty comes back from the database as "object"
        a, b = (pd.to_numeric(d[column], errors="coerce") for d in (reference, current))
        ref[column] = a.fillna(a.median())
        cur[column] = b.fillna(a.median())
    categories = {}
    for column in CATEGORICAL:
        a = reference[column].map(lambda v: "Unknown" if pd.isna(v) else str(v))
        b = current[column].map(lambda v: "Unknown" if pd.isna(v) else str(v))
        levels = {v: i for i, v in enumerate(sorted(set(a) | set(b)))}
        categories[len(ref.columns)] = None
        ref[column], cur[column] = a.map(levels), b.map(levels)
    detector = TabularDrift(ref.to_numpy(float), p_val=p_val, categories_per_feature=categories)
    data = detector.predict(cur.to_numpy(float), drift_type="feature")["data"]
    return pd.DataFrame({"feature": ref.columns, "p_value": data["p_val"],
                         "distance": data["distance"], "drift": data["is_drift"].astype(int)})


def run(window=200, minimum=30, eng=None):
    eng = eng or db.engine()
    reference_file = config.MODEL_DIR / "reference.csv"
    raw = db.read("raw_listings", eng)
    if not reference_file.exists() or len(raw) < minimum:
        log.info("drift skipped: needs an exported model and at least %s listings", minimum)
        return None
    current = raw.tail(window)  # rows are appended in scraping order
    report = detect(pd.read_csv(reference_file), current)
    report["checked_at"] = datetime.now(timezone.utc).replace(tzinfo=None)
    report["current_rows"] = len(current)
    db.write(report, "drift_reports", eng)
    log.info("drift on %s latest listings:\n%s", len(current),
             report[["feature", "p_value", "drift"]].to_string(index=False))
    return report
