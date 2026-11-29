"""
maḥṣūl — Agricultural Research Dataset Acquisition Script
Verifies availability, downloads lightweight tabular files from Zenodo / Mendeley / AMSActa,
records checksums, row counts, and known limitations in data/registry/research_manifest.json.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw" / "research"
REGISTRY_DIR = BASE_DIR / "data" / "registry"

RAW_DIR.mkdir(parents=True, exist_ok=True)
REGISTRY_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_zenodo_tabular(record_id: str, dataset_id: str, name: str, max_file_mb: float = 50.0) -> dict:
    """Query Zenodo REST API and download tabular files (csv/xlsx/ods/txt) under max_file_mb."""
    api_url = f"https://zenodo.org/api/records/{record_id}"
    entry = {
        "dataset_id": dataset_id,
        "name": name,
        "source_url": f"https://zenodo.org/records/{record_id}",
        "doi": f"10.5281/zenodo.{record_id}",
        "download_date": datetime.now(timezone.utc).isoformat(),
        "files": [],
        "processing_status": "pending",
    }
    try:
        r = requests.get(api_url, timeout=30)
        r.raise_for_status()
        meta = r.json()
        entry["license"] = meta.get("metadata", {}).get("license", {}).get("id", "unknown")
        files = meta.get("files", [])
        target_dir = RAW_DIR / dataset_id
        target_dir.mkdir(parents=True, exist_ok=True)

        for f in files:
            fname = f.get("key", "")
            size_mb = f.get("size", 0) / (1024 * 1024)
            ext = Path(fname).suffix.lower()
            if ext in (".csv", ".xlsx", ".xls", ".tsv", ".json") and size_mb <= max_file_mb:
                dl_url = f["links"]["self"]
                out_path = target_dir / fname
                print(f"Downloading {dataset_id}/{fname} ({size_mb:.2f} MB)...")
                with requests.get(dl_url, stream=True, timeout=60) as dl:
                    dl.raise_for_status()
                    with open(out_path, "wb") as out:
                        for chunk in dl.iter_content(chunk_size=65536):
                            out.write(chunk)
                entry["files"].append({
                    "filename": fname,
                    "size_bytes": f.get("size"),
                    "sha256": sha256_file(out_path),
                    "path": str(out_path.relative_to(BASE_DIR)),
                })
        entry["processing_status"] = "downloaded" if entry["files"] else "no_lightweight_tabular_files"
    except Exception as exc:
        entry["processing_status"] = f"inaccessible: {exc}"
    return entry


def main():
    manifest = []
    zenodo_targets = [
        ("16912088", "D1", "Aalto/UC Davis Lettuce Biomass & Nutrient Solution (NFT)"),
        ("17794636", "D4", "University of Liverpool Red Batavia Nutrient Ratio Experiment"),
        ("21300353", "D7", "Aeroponic Lettuce Airflow Trial"),
    ]
    for rec_id, ds_id, name in zenodo_targets:
        print(f"Checking {ds_id} (Zenodo {rec_id})...")
        manifest.append(fetch_zenodo_tabular(rec_id, ds_id, name))

    out_path = REGISTRY_DIR / "research_manifest.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Research manifest saved to {out_path}")


if __name__ == "__main__":
    main()
