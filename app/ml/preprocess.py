"""Scikit-learn compatible preprocessing: log transform, winsorise, standardise."""
from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import LOG_FEATURES


class LogTransformer(BaseEstimator, TransformerMixin):
    def __init__(self, columns=()):
        self.columns = columns

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = np.array(X, dtype=float, copy=True)
        cols = list(self.columns)
        if cols:
            X[:, cols] = np.log1p(np.clip(X[:, cols], 0, None))
        return X


class Winsorizer(BaseEstimator, TransformerMixin):
    """Clip each column to its [lower, upper] quantiles learned at fit time."""

    def __init__(self, lower=0.01, upper=0.99):
        self.lower = lower
        self.upper = upper

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lo_ = np.quantile(X, self.lower, axis=0)
        self.hi_ = np.quantile(X, self.upper, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.lo_, self.hi_)


def build_preprocessor(features: list[str]) -> Pipeline:
    log_idx = [i for i, f in enumerate(features) if f in LOG_FEATURES]
    return Pipeline([
        ("log", LogTransformer(columns=log_idx)),
        ("winsorize", Winsorizer(0.01, 0.99)),
        ("scale", StandardScaler()),
    ])
