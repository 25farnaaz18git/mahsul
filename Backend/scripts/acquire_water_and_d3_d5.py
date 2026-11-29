"""
maḥṣūl — Acquire Saudi Regional Water Chemistry, D3 (Bologna WUE), and D5 (Aeroponics Yield)
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
WATER_DIR = BASE_DIR / "data" / "raw" / "water"
D3_DIR = BASE_DIR / "data" / "raw" / "research" / "D3"
D5_DIR = BASE_DIR / "data" / "raw" / "research" / "D5"

for d in (WATER_DIR, D3_DIR, D5_DIR):
    d.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def acquire_kaust_pdf() -> dict:
    url = "https://hse.kaust.edu.sa/wp-content/uploads/2024/11/Drinking-Water-Quality-in-the-Kingdom-of-Saudi-Arabia.pdf"
    out = WATER_DIR / "kaust_saudi_drinking_water_2024.pdf"
    if not out.exists():
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        out.write_bytes(r.content)
    data = out.read_bytes()
    print(f"KAUST PDF: {len(data)} bytes")
    return {"source": url, "file": str(out.relative_to(BASE_DIR)), "bytes": len(data), "sha256": sha256_bytes(data)}


def inspect_nature_eastern_gw() -> dict:
    url = "https://www.nature.com/articles/s41598-024-70610-4"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    tables = re.findall(r'href=["\']([^"\']*tables/\d+[^"\']*)["\']', r.text)
    print("Nature Eastern Province tables:", tables[:10])
    # Fetch table 1 if available
    extracted = []
    for t_path in tables[:3]:
        t_url = t_path if t_path.startswith("http") else f"https://www.nature.com{t_path}"
        tr = requests.get(t_url, headers=HEADERS, timeout=30)
        if tr.status_code == 200:
            out_html = WATER_DIR / f"nature_{t_path.strip('/').replace('/', '_')}.html"
            out_html.write_text(tr.text, encoding="utf-8")
            extracted.append(str(out_html.relative_to(BASE_DIR)))
    return {"source": url, "tables_saved": extracted}


def acquire_d3_bologna() -> dict:
    url = "https://amsacta.unibo.it/id/eprint/8155/"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    links = re.findall(r'href=["\'](https?://amsacta\.unibo\.it/id/eprint/8155/\d+/[^"\']+)["\']', r.text)
    links = list(dict.fromkeys(links))
    print("D3 Bologna links:", links)
    downloaded = []
    for link in links:
        fname = link.split("/")[-1]
        if any(fname.lower().endswith(ext) for ext in (".csv", ".xlsx", ".xls", ".ods", ".txt", ".pdf", ".zip")):
            fr = requests.get(link, headers=HEADERS, timeout=60)
            if fr.status_code == 200 and len(fr.content) < 50 * 1024 * 1024:
                out = D3_DIR / fname
                out.write_bytes(fr.content)
                downloaded.append({"filename": fname, "bytes": len(fr.content), "sha256": sha256_bytes(fr.content)})
                print(f"  Downloaded D3/{fname} ({len(fr.content)} bytes)")
    return {"dataset_id": "D3", "source_url": url, "downloaded": downloaded, "links_found": links}


def inspect_d5_mendeley() -> dict:
    url = "https://data.mendeley.com/datasets/wmyktpx9hv/1"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    # Look for file metadata or download URLs in Next.js / Mendeley hydration JSON
    file_ids = re.findall(r'"id":"([a-f0-9-]{36})"', r.text)
    filenames = re.findall(r'"filename":"([^"]+)"', r.text)
    print("D5 filenames found:", filenames[:10])
    # Try Mendeley v2 public API
    api_url = "https://data.mendeley.com/api/datasets/wmyktpx9hv?version=1"
    ar = requests.get(api_url, headers={"Accept": "application/json", **HEADERS}, timeout=20)
    print("D5 API status:", ar.status_code)
    downloaded = []
    for fname in set(filenames):
        if fname.lower().endswith((".csv", ".xlsx", ".xls")):
            dl_url = f"https://data.mendeley.com/public-files/datasets/wmyktpx9hv/files/{fname}"
            print(f"  Candidate D5 file: {fname}")
    # Also check direct file download links in HTML
    dl_links = re.findall(r'https://data\.mendeley\.com/public-files/datasets/wmyktpx9hv/files/[^"\'\s<>]+', r.text)
    for dl in set(dl_links):
        fr = requests.get(dl, headers=HEADERS, timeout=60)
        if fr.status_code == 200:
            fname = dl.split("/")[-1].split("?")[0]
            out = D5_DIR / fname
            out.write_bytes(fr.content)
            downloaded.append({"filename": fname, "bytes": len(fr.content), "sha256": sha256_bytes(fr.content)})
            print(f"  Downloaded D5/{fname} ({len(fr.content)} bytes)")
    return {"dataset_id": "D5", "source_url": url, "filenames_found": list(set(filenames)), "dl_links": list(set(dl_links)), "downloaded": downloaded}


def _safe(fn):
    try:
        return fn()
    except Exception as exc:
        print(f"  !! {fn.__name__} failed: {exc}")
        return {"status": "inaccessible", "error": str(exc)}


if __name__ == "__main__":
    res = {
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "kaust": _safe(acquire_kaust_pdf),
        "nature_eastern_gw": _safe(inspect_nature_eastern_gw),
        "d3_bologna": _safe(acquire_d3_bologna),
        "d5_aeroponics": _safe(inspect_d5_mendeley),
    }
    out_json = BASE_DIR / "data" / "registry" / "water_d3_d5_acquisition.json"
    out_json.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("Saved acquisition log to", out_json)
