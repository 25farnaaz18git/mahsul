"""
maḥṣūl — Lightweight, pure-NumPy ML estimators (Ridge Regression & Mean Baseline)
Avoids Windows Application Control DLL blocks on scipy._batched_linalg while
preserving exact closed-form Ridge math and standard fit/predict API.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


class NumpyMeanBaseline:
    """Mean baseline regressor."""
    def __init__(self):
        self.mean_: float = 0.0

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "NumpyMeanBaseline":
        self.mean_ = float(np.mean(y))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.full(len(X), self.mean_, dtype=float)


class NumpyRidgePipeline:
    """
    Pure-NumPy preprocessing (median imputation, standard scaling, one-hot encoding)
    + closed-form Ridge Regression: w = (X^T X + alpha * I)^-1 X^T y.
    """
    def __init__(self, numeric_cols: list[str], categorical_cols: list[str], alpha: float = 1.0):
        self.numeric_cols = numeric_cols
        self.categorical_cols = categorical_cols
        self.alpha = alpha
        self.medians_: dict[str, float] = {}
        self.means_: np.ndarray | None = None
        self.stds_: np.ndarray | None = None
        self.categories_: dict[str, list[str]] = {}
        self.weights_: np.ndarray | None = None
        self.intercept_: float = 0.0

    def _transform(self, X: pd.DataFrame, fit: bool = False) -> np.ndarray:
        num_parts = []
        for col in self.numeric_cols:
            vals = pd.to_numeric(X[col], errors="coerce").to_numpy(dtype=float)
            if fit:
                self.medians_[col] = float(np.nanmedian(vals)) if not np.all(np.isnan(vals)) else 0.0
            vals = np.where(np.isnan(vals), self.medians_[col], vals)
            num_parts.append(vals)

        X_num = np.column_stack(num_parts) if num_parts else np.empty((len(X), 0))
        if fit and X_num.shape[1] > 0:
            self.means_ = np.mean(X_num, axis=0)
            self.stds_ = np.where(np.std(X_num, axis=0) == 0, 1.0, np.std(X_num, axis=0))
        if X_num.shape[1] > 0:
            X_num = (X_num - self.means_) / self.stds_

        cat_parts = []
        for col in self.categorical_cols:
            col_vals = X[col].astype(str).tolist()
            if fit:
                self.categories_[col] = sorted(set(col_vals))
            for cat in self.categories_[col]:
                cat_parts.append(np.array([1.0 if v == cat else 0.0 for v in col_vals]))

        X_cat = np.column_stack(cat_parts) if cat_parts else np.empty((len(X), 0))
        return np.hstack([X_num, X_cat])

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "NumpyRidgePipeline":
        X_mat = self._transform(X, fit=True)
        y_vec = np.asarray(y, dtype=float)
        self.intercept_ = float(np.mean(y_vec))
        y_centered = y_vec - self.intercept_

        n_features = X_mat.shape[1]
        reg = self.alpha * np.eye(n_features)
        self.weights_ = np.linalg.solve(X_mat.T @ X_mat + reg, X_mat.T @ y_centered)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_mat = self._transform(X, fit=False)
        return self.intercept_ + X_mat @ self.weights_
