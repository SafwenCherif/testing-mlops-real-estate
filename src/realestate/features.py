"""Cleaning and feature engineering, fitted on training data only.

The same fitted object runs in training and in the API, so there is no leakage and no
training/serving skew.
"""
import hashlib

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .schema import FLAG_COLUMNS

NUMERIC = ["LotArea", "TotRmsAbvGrd", "Bedroom", "FullBath", "FloorNumber", "SqmPerRoom",
           "BathPerBedroom", "LuxuryScore", "Premium_Features_Count", "FloorNumber_Missing"]
CATEGORICAL = ["City", "Neighborhood", "PropertyCondition", "Standing", "Geo_Cluster"]
UNUSED_FLAGS = {"IsGroundFloor", "HasBalcony", "IsHighStanding", "MentionsSeaView", "MentionsLuxury"}
BINARY = [c for c in FLAG_COLUMNS if c not in UNUSED_FLAGS]
PREMIUM = ["HasElevator", "HasPool", "HasGarage", "CentralAir", "HasSecurity"]


def clean(df):
    """Business rules that select valid rows (nothing is learned from the data here)."""
    df = df.drop_duplicates(subset=[c for c in df.columns if c not in ("url", "scraped_at")])
    df = df[(df["OriginalCurrency"] == "TND") & df["SalePrice"].between(40_000, 6_000_000)]
    for column, cap in (("Bedroom", 10), ("FullBath", 10), ("LotArea", 1000)):
        df = df[df[column].isna() | (df[column] <= cap)]
    return df.dropna(subset=["City", "lat", "lon"]).reset_index(drop=True)


def is_test(df, share=5):
    """Stable split: an ad stays in the same set however much the data grows."""
    def bucket(row):
        key = "|".join(str(v) for v in row)
        return int(hashlib.md5(key.encode()).hexdigest(), 16) % share == 0
    columns = ["SalePrice", "LotArea", "Bedroom", "City", "Neighborhood"]
    return np.array([bucket(r) for r in df[columns].itertuples(index=False)])


def _ratio(a, b):
    return a / b.replace(0, 1)


class FeatureBuilder(BaseEstimator, TransformerMixin):
    """Imputation, engineered features and geographic clusters."""

    FILL = ["LotArea", "TotRmsAbvGrd", "Bedroom", "FullBath"]

    def __init__(self, n_clusters=6):
        self.n_clusters = n_clusters

    def fit(self, X, y=None):
        X = self._numbers(X)
        self.medians_ = X[self.FILL + ["FloorNumber", "lat", "lon"]].median().fillna(0)
        self.city_medians_ = X.groupby("City")[self.FILL].median()
        self.place_coords_ = X.groupby(["City", "Neighborhood"])[["lat", "lon"]].median()
        self.city_coords_ = X.groupby("City")[["lat", "lon"]].median()
        mode = X["PropertyCondition"].mode()
        self.condition_ = mode.iloc[0] if len(mode) else "good"
        coords = X[["lat", "lon"]].dropna()
        self.kmeans_ = KMeans(n_clusters=min(self.n_clusters, len(coords)), random_state=42,
                              n_init=10).fit(coords.to_numpy())
        return self

    def _numbers(self, X):
        X = X.copy()
        for column in ["LotArea", "TotRmsAbvGrd", "Bedroom", "FullBath", "FloorNumber", "lat", "lon"]:
            X[column] = pd.to_numeric(X.get(column), errors="coerce").astype(float)
        for column in FLAG_COLUMNS:
            values = X[column] if column in X else pd.Series(0, index=X.index)
            X[column] = pd.to_numeric(values, errors="coerce").fillna(0).astype(int)
        for column in ["City", "Neighborhood", "PropertyCondition", "Standing"]:
            values = X[column] if column in X else pd.Series(None, index=X.index)
            X[column] = values.astype(object).where(values.notna(), None)
        return X

    def transform(self, X):
        X = self._numbers(X)
        # Missing coordinates (typical API call) come from the place learned in training.
        place = pd.MultiIndex.from_frame(X[["City", "Neighborhood"]])
        for column in ("lat", "lon"):
            by_place = pd.Series(self.place_coords_[column].reindex(place).to_numpy(), index=X.index)
            X[column] = (X[column].fillna(by_place)
                         .fillna(X["City"].map(self.city_coords_[column]))
                         .fillna(self.medians_[column]))
        for column in self.FILL:
            X[column] = (X[column].fillna(X["City"].map(self.city_medians_[column]))
                         .fillna(self.medians_[column]))
        X["FloorNumber_Missing"] = X["FloorNumber"].isna().astype(int)
        X["FloorNumber"] = X["FloorNumber"].fillna(self.medians_["FloorNumber"])
        X["SqmPerRoom"] = _ratio(X["LotArea"], X["TotRmsAbvGrd"])
        X["BathPerBedroom"] = _ratio(X["FullBath"], X["Bedroom"])
        X["LuxuryScore"] = (2 * (X["IsHighStanding"] + X["HasPool"] + X["SeaView"] + X["MentionsLuxury"])
                            + X["HasSecurity"] + X["HasElevator"] + X["HasGarage"])
        X["Premium_Features_Count"] = X[PREMIUM].sum(axis=1)
        X["Geo_Cluster"] = self.kmeans_.predict(X[["lat", "lon"]].to_numpy()).astype(str)
        X["Standing"] = X["Standing"].fillna("Unknown")
        X["PropertyCondition"] = X["PropertyCondition"].fillna(self.condition_)
        X["City"] = X["City"].fillna("Unknown")
        X["Neighborhood"] = X["Neighborhood"].fillna("Unknown")
        return X[NUMERIC + BINARY + CATEGORICAL]


def build_model(regressor):
    """Full pipeline: raw listing in, price in TND out (the target is learned as log1p)."""
    columns = ColumnTransformer([
        ("numeric", StandardScaler(), NUMERIC),
        ("binary", "passthrough", BINARY),
        ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])
    pipeline = Pipeline([("features", FeatureBuilder()), ("columns", columns), ("model", regressor)])
    return TransformedTargetRegressor(regressor=pipeline, func=np.log1p, inverse_func=np.expm1)
