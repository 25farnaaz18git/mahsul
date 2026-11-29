"""
maḥṣūl — Build Consolidated Dataset Registry (data/registry/consolidated_registry.json)
Records only actually verified/downloaded datasets, exact row/col counts, checksums, licenses, and limitations.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
REG_DIR = BASE_DIR / "data" / "registry"
REG_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    registry = []

    # 1. Regional manifests (Open-Meteo climate & air quality)
    reg_manifest = REG_DIR / "regional_manifest.json"
    if reg_manifest.exists():
        registry.extend(json.loads(reg_manifest.read_text(encoding="utf-8")))

    # 2. Eastern Province Groundwater (Nature Sci Rep 2024)
    gw_csv = BASE_DIR / "data" / "regional" / "eastern_province_groundwater_table1.csv"
    if gw_csv.exists():
        df_gw = pd.read_csv(gw_csv)
        registry.append({
            "dataset_id": "REG-WATER-01",
            "name": "Eastern Province Groundwater Quality Statistics (Nature Sci Rep 2024)",
            "source_url": "https://www.nature.com/articles/s41598-024-70610-4",
            "doi": "10.1038/s41598-024-70610-4",
            "license": "CC BY 4.0",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(gw_csv),
            "row_count": int(len(df_gw)),
            "column_count": int(len(df_gw.columns)),
            "features": list(df_gw.columns),
            "geographical_coverage": "Eastern Province (Dammam/Al-Ahsa region), Saudi Arabia",
            "temporal_coverage": "Published 2024 study",
            "processing_status": "cleaned_csv",
            "known_limitations": "Aggregate summary statistics (Mean, SD, Min, Max) for groundwater; not individual farm water chemistry.",
        })

    # 3. KAUST Drinking Water Quality Report PDF
    kaust_pdf = BASE_DIR / "data" / "raw" / "water" / "kaust_saudi_drinking_water_2024.pdf"
    if kaust_pdf.exists():
        registry.append({
            "dataset_id": "REG-WATER-02",
            "name": "Drinking Water Quality in the Kingdom of Saudi Arabia (KAUST HSE 2024)",
            "source_url": "https://hse.kaust.edu.sa/wp-content/uploads/2024/11/Drinking-Water-Quality-in-the-Kingdom-of-Saudi-Arabia.pdf",
            "license": "Public Institutional Report",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(kaust_pdf),
            "row_count": None,
            "column_count": None,
            "geographical_coverage": "Kingdom of Saudi Arabia",
            "processing_status": "raw_pdf_archived",
            "known_limitations": "PDF report archived; tabular extraction pending.",
        })

    # 4. D4 Staged Red Batavia Harvest
    d4_csv = BASE_DIR / "data" / "staged" / "d4_red_batavia_harvest.csv"
    if d4_csv.exists():
        df4 = pd.read_csv(d4_csv)
        registry.append({
            "dataset_id": "D4",
            "name": "University of Liverpool Red Batavia Nutrient Ratio Experiment",
            "source_url": "https://zenodo.org/records/17794636",
            "doi": "10.5281/zenodo.17794636",
            "license": "cc-by-4.0",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(d4_csv),
            "row_count": int(len(df4)),
            "column_count": int(len(df4.columns)),
            "features": list(df4.columns),
            "target_variables": ["yield_component_fw_g", "overall_fw_g", "yield_component_dw_g"],
            "geographical_coverage": "University of Liverpool (UK controlled vertical hydroponic towers)",
            "temporal_coverage": "28-day experiment (March 2023)",
            "processing_status": "cleaned_and_used_for_ml",
            "known_limitations": "Single 28-day vertical tower experiment; Red Batavia lettuce only.",
        })

    # 5. D7 Staged Aeroponic Microclimate
    d7_csv = BASE_DIR / "data" / "staged" / "d7_aeroponic_microclimate.csv"
    if d7_csv.exists():
        df7 = pd.read_csv(d7_csv)
        registry.append({
            "dataset_id": "D7",
            "name": "Aeroponic Lettuce Airflow Trial (Mendonca et al.)",
            "source_url": "https://zenodo.org/records/21300353",
            "doi": "10.5281/zenodo.21300353",
            "license": "cc-by-4.0",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(d7_csv),
            "row_count": int(len(df7)),
            "column_count": int(len(df7.columns)),
            "features": list(df7.columns),
            "geographical_coverage": "Controlled aeroponic chambers",
            "temporal_coverage": "2025-07-11 to 2025-08-12",
            "processing_status": "cleaned_microclimate_only",
            "known_limitations": "Contains chamber microclimate 3-day means and ANOVA summary p-values, not individual plant-level yield rows for ML training.",
        })

    # 6. D3 Staged Bologna WUE & D5 status
    d3_csv = BASE_DIR / "data" / "staged" / "d3_bologna_wue.csv"
    if d3_csv.exists():
        df3 = pd.read_csv(d3_csv)
        registry.append({
            "dataset_id": "D3",
            "name": "University of Bologna Water-Use Efficiency in Vertical Farms",
            "source_url": "https://amsacta.unibo.it/id/eprint/8155/",
            "license": "CC BY 4.0",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(d3_csv),
            "row_count": int(len(df3)),
            "column_count": int(len(df3.columns)),
            "features": list(df3.columns),
            "geographical_coverage": "University of Bologna vertical farm trials (ebb-and-flow hydroponics & aeroponics)",
            "processing_status": "cleaned_csv",
            "known_limitations": "Water-use efficiency benchmarks across accounting boundaries; not time-series growth labels.",
        })

    d3_d5 = REG_DIR / "d3_d5_result.json"
    if d3_d5.exists():
        info = json.loads(d3_d5.read_text(encoding="utf-8"))
        if "D5" in info:
            registry.append({
                "dataset_id": "D5",
                "name": "Aeroponics Yield Dataset (Mendeley)",
                "source_url": "https://data.mendeley.com/datasets/wmyktpx9hv/1",
                "doi": "10.17632/wmyktpx9hv.1",
                "processing_status": info["D5"].get("status"),
                "known_limitations": "Mendeley dataset page is JS-rendered and public-api returned HTTP 502; manual browser download required if needed.",
            })

    out = REG_DIR / "consolidated_registry.json"
    out.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    print(f"Consolidated registry written with {len(registry)} entries to {out}")


if __name__ == "__main__":
    main()
