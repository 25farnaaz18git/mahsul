# maḥṣūl (محصول) — Model Evaluation Report

**Generated:** 2026-11-28  
**Dataset:** D4 — University of Liverpool Red Batavia Nutrient Ratio Experiment (`10.5281/zenodo.17794636`, CC BY 4.0)  
**Target Variable:** `yield_component_fw_g` (marketable fresh weight in `g/plant` at 28 days)  
**Artifact:** `models/hydroponics_lettuce_biomass.joblib`  
**Manifest:** `models/hydroponics_lettuce_biomass_manifest.json`

## 1. Dataset & Split Methodology
- **Cleaned sample count:** `385` individual Red Batavia lettuce plants across 3 dosing regimes (`Treatment_1`, `Treatment_2`, `Control`).
- **Treatment means (`yield_component_fw_g`):**
  - `Control`: `51.90 g`
  - `Treatment_1`: `51.97 g`
  - `Treatment_2`: `52.80 g`
- **Leakage prevention:** Deterministic grouped holdout (`GroupShuffleSplit`, `seed=42`, `test_size=0.25`) grouped by `tower_id` so plants grown in the same vertical tower never appear in both training and test sets.
- **Features:** `longest_leaf_mm`, `widest_leaf_mm`, `head_width_mm`, `leaf_number` (standardized, median-imputed on train fold only), and `treatment` (one-hot encoded).

## 2. Held-Out Evaluation Metrics

| Model | MAE (`g/plant`) | RMSE (`g/plant`) | R² | Selected |
|---|---:|---:|---:|:---:|
| `mean_baseline` | 9.974 | 12.442 | -0.0082 | No |
| `ridge_regression_alpha_1` | 5.829 | 7.667 | 0.6172 | No |
| `ridge_regression_alpha_10` | **5.806** | **7.661** | **0.6178** | **Yes** |

## 3. Domain Boundaries & Abstention Rules
- **Supported domain:** Hydroponic `lettuce` (`age_days` in `[1.0, 35.0]`).
- **Strict abstention:** `YieldSense AI` (`app/engines/yieldsense.py`) returns `out_of_domain` for non-lettuce crops (tomato, basil, strawberry, spinach) or out-of-range crop ages, and `insufficient_data` for aeroponic systems until an aeroponic yield dataset with plant/spot-level yield targets is validated.
- **Limitations:** Trained on a single 28-day vertical tower experiment; requires morphological measurements (`longest_leaf_mm`, `widest_leaf_mm`, `head_width_mm`, `leaf_number`) for full accuracy.
