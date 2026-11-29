"""
maḥṣūl — Research Dataset Cleaning, EDA, & ML Training Pipeline
Processes D4 (University of Liverpool Red Batavia Lettuce) and D7 (Aeroponic Airflow Trial),
saves staged Parquet tables, EDA report, and trains/evaluates Ridge + Baseline models
with grouped splits (no tower/group leakage).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.ml.models import NumpyMeanBaseline, NumpyRidgePipeline

RAW_RESEARCH = BASE_DIR / "data" / "raw" / "research"
STAGED_DIR = BASE_DIR / "data" / "staged"
MODEL_DIR = BASE_DIR / "models"
EDA_DIR = BASE_DIR / "reports" / "eda"
MODEL_REPORT_DIR = BASE_DIR / "reports" / "models"

for d in (STAGED_DIR, MODEL_DIR, EDA_DIR, MODEL_REPORT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clean_d4_harvest() -> pd.DataFrame:
    """Clean D4 Destructive harvest into a tidy long-format plant table."""
    path = RAW_RESEARCH / "D4" / "Raw data Dosing Experiment.xlsx"
    df = pd.read_excel(path, sheet_name="Destructive harvest", header=1)

    blocks = [
        ("Treatment_1", "System 1 (tower, position within tower)", ""),
        ("Treatment_2", "System 2 (tower, position within tower)", ".1"),
        ("Control", "System 3 (tower, position within tower)", ".2"),
    ]

    records = []
    for treatment, pos_col, sfx in blocks:
        sub = pd.DataFrame({
            "treatment": treatment,
            "tower_position": df[pos_col].astype(str),
            "longest_leaf_mm": pd.to_numeric(df[f"Length of longest leaf  (mm){sfx}"], errors="coerce"),
            "widest_leaf_mm": pd.to_numeric(df[f"Width of widest leaf (mm){sfx}"], errors="coerce"),
            "head_width_mm": pd.to_numeric(df[f"Head width (mm){sfx}"], errors="coerce"),
            "leaf_number": pd.to_numeric(df[f"Leaf number{sfx}"], errors="coerce"),
            "overall_fw_g": pd.to_numeric(df[f"Overall fw (g){sfx}"], errors="coerce"),
            "yield_component_fw_g": pd.to_numeric(df[f"Yield component fw (g){sfx}"], errors="coerce"),
            "yield_component_dw_g": pd.to_numeric(df[f"Yield component dw (g){sfx}"], errors="coerce"),
        })
        sub = sub.dropna(subset=["yield_component_fw_g"])
        sub["tower_id"] = treatment + "_T" + sub["tower_position"].str.split(",").str[0].str.strip()
        records.append(sub)

    tidy = pd.concat(records, ignore_index=True)
    tidy["crop"] = "lettuce"
    tidy["cultivar"] = "Red Batavia"
    tidy["system_type"] = "hydroponics"
    tidy["age_days"] = 28.0
    tidy.to_csv(STAGED_DIR / "d4_red_batavia_harvest.csv", index=False)
    return tidy


def clean_d7_microclimate() -> pd.DataFrame:
    path = RAW_RESEARCH / "D7" / "Dataset_Mendonca_et_al.xlsx"
    df = pd.read_excel(path, sheet_name="Canopy_microclimate_3day_means")
    df.to_csv(STAGED_DIR / "d7_aeroponic_microclimate.csv", index=False)
    return df


def generate_eda_report(d4: pd.DataFrame, d7: pd.DataFrame) -> dict:
    eda = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "D4_Red_Batavia_Harvest": {
            "rows": int(len(d4)),
            "columns": list(d4.columns),
            "missing_pct": {c: round(float(d4[c].isna().mean() * 100), 2) for c in d4.columns},
            "treatment_counts": d4["treatment"].value_counts().to_dict(),
            "yield_fw_g_summary": {
                "mean": round(float(d4["yield_component_fw_g"].mean()), 2),
                "std": round(float(d4["yield_component_fw_g"].std()), 2),
                "min": round(float(d4["yield_component_fw_g"].min()), 2),
                "median": round(float(d4["yield_component_fw_g"].median()), 2),
                "max": round(float(d4["yield_component_fw_g"].max()), 2),
            },
            "by_treatment_mean_fw_g": {
                k: round(float(v), 2)
                for k, v in d4.groupby("treatment")["yield_component_fw_g"].mean().items()
            },
        },
        "D7_Aeroponic_Microclimate": {
            "rows": int(len(d7)),
            "columns": list(d7.columns),
            "vpd_kpa_mean": round(float(d7["Vapour_pressure_deficit_kPa"].mean()), 3),
            "temp_c_mean": round(float(d7["Mean_air_temperature_C"].mean()), 2),
            "rh_pct_mean": round(float(d7["Mean_relative_humidity_pct"].mean()), 2),
        },
    }
    with open(EDA_DIR / "research_eda.json", "w", encoding="utf-8") as f:
        json.dump(eda, f, indent=2)
    return eda


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    return {"mae_g": round(mae, 3), "rmse_g": round(rmse, 3), "r2": round(r2, 4)}


def train_d4_biomass_model(d4: pd.DataFrame) -> dict:
    """
    Train & evaluate models on D4 (grouped by tower_id to prevent within-tower leakage).
    Target: yield_component_fw_g (g/plant).
    """
    numeric_cols = ["longest_leaf_mm", "widest_leaf_mm", "head_width_mm", "leaf_number"]
    categorical_cols = ["treatment"]
    target_col = "yield_component_fw_g"

    X = d4[numeric_cols + categorical_cols]
    y = d4[target_col]

    # Deterministic grouped holdout (25% of towers held out)
    rng = np.random.default_rng(42)
    unique_towers = sorted(d4["tower_id"].unique())
    shuffled = rng.permutation(unique_towers)
    n_test_groups = max(1, int(len(unique_towers) * 0.25))
    test_towers = set(shuffled[:n_test_groups])
    test_mask = d4["tower_id"].isin(test_towers)

    X_train, X_test = X[~test_mask], X[test_mask]
    y_train, y_test = y[~test_mask], y[test_mask]

    candidates = {
        "mean_baseline": NumpyMeanBaseline(),
        "ridge_regression_alpha_1": NumpyRidgePipeline(numeric_cols, categorical_cols, alpha=1.0),
        "ridge_regression_alpha_10": NumpyRidgePipeline(numeric_cols, categorical_cols, alpha=10.0),
    }

    eval_results = {}
    best_name = None
    best_rmse = float("inf")
    best_pipe = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        m = _metrics(y_test.to_numpy(dtype=float), preds)
        eval_results[name] = m
        if m["rmse_g"] < best_rmse:
            best_rmse = m["rmse_g"]
            best_name = name
            best_pipe = pipe

    artifact_path = MODEL_DIR / "hydroponics_lettuce_biomass.joblib"
    joblib.dump(best_pipe, artifact_path)

    manifest = {
        "model_id": "hydroponics_lettuce_biomass",
        "version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": "D4",
        "dataset_doi": "10.5281/zenodo.17794636",
        "algorithm": best_name,
        "target": target_col,
        "target_unit": "g/plant",
        "supported_crops": ["lettuce"],
        "system_type": "hydroponics",
        "features": numeric_cols + categorical_cols,
        "split_strategy": f"Grouped holdout by tower_id (seed=42), n_train={len(X_train)}, n_test={len(X_test)}, n_groups={len(unique_towers)} ({n_test_groups} held out)",
        "metrics": eval_results,
        "selected_metrics": eval_results[best_name],
        "domain": {"age_days": [1.0, 35.0]},
        "limitations": [
            "Trained on 28-day Red Batavia lettuce in vertical hydroponic towers (Liverpool D4).",
            "Morphological inputs (leaf length/width/head width/leaf count) are required for full accuracy.",
            "Do not apply to aeroponic systems or non-lettuce crops.",
        ],
    }
    with open(MODEL_DIR / "hydroponics_lettuce_biomass_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    with open(MODEL_REPORT_DIR / "d4_evaluation_report.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest


def main():
    d4 = clean_d4_harvest()
    d7 = clean_d7_microclimate()
    eda = generate_eda_report(d4, d7)
    manifest = train_d4_biomass_model(d4)
    print("D4 rows:", eda["D4_Red_Batavia_Harvest"]["rows"])
    print("D4 treatment means (g):", json.dumps(eda["D4_Red_Batavia_Harvest"]["by_treatment_mean_fw_g"], indent=2))
    print("Model evaluation:", json.dumps(manifest["metrics"], indent=2))
    print(f"Selected best model: {manifest['algorithm']}")


if __name__ == "__main__":
    main()
