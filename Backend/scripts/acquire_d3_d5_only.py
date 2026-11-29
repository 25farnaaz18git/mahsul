"""Acquire D3 (Bologna WUE) and inspect D5 (Mendeley Aeroponics) cleanly."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
D3_DIR = BASE_DIR / "data" / "raw" / "research" / "D3"
D5_DIR = BASE_DIR / "data" / "raw" / "research" / "D5"
D3_DIR.mkdir(parents=True, exist_ok=True)
D5_DIR.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def main():
    out = {}
    # D3 Bologna
    try:
        r3 = requests.get("https://amsacta.unibo.it/id/eprint/8155/", headers=H, timeout=20)
        r3.raise_for_status()
        links = list(dict.fromkeys(re.findall(r'https?://amsacta\.unibo\.it/id/eprint/8155/\d+/[^"\'\s<>]+', r3.text)))
        dl_d3 = []
        for l in links:
            fn = l.split("/")[-1]
            if fn.lower().endswith((".csv", ".xlsx", ".xls", ".ods", ".txt", ".pdf")):
                fr = requests.get(l, headers=H, timeout=25)
                if fr.status_code == 200 and len(fr.content) < 25 * 1024 * 1024:
                    (D3_DIR / fn).write_bytes(fr.content)
                    dl_d3.append({"filename": fn, "bytes": len(fr.content), "sha256": hashlib.sha256(fr.content).hexdigest()})
                    print("Downloaded D3:", fn, len(fr.content))
        out["D3"] = {"status": "downloaded" if dl_d3 else "no_tabular_links", "links": links, "files": dl_d3}
    except Exception as exc:
        out["D3"] = {"status": f"error: {exc}"}

    # D5 Mendeley
    try:
        r5 = requests.get("https://data.mendeley.com/datasets/wmyktpx9hv/1", headers=H, timeout=20)
        r5.raise_for_status()
        fnames = list(set(re.findall(r'"filename":"([^"]+)"', r5.text)))
        dl_links = list(set(re.findall(r'https://data\.mendeley\.com/public-files/datasets/wmyktpx9hv/files/[^"\'\s<>]+', r5.text)))
        dl_d5 = []
        for l in dl_links:
            fr = requests.get(l, headers=H, timeout=25)
            if fr.status_code == 200:
                fn = l.split("/")[-1].split("?")[0]
                (D5_DIR / fn).write_bytes(fr.content)
                dl_d5.append({"filename": fn, "bytes": len(fr.content), "sha256": hashlib.sha256(fr.content).hexdigest()})
                print("Downloaded D5:", fn, len(fr.content))
        out["D5"] = {"status": "downloaded" if dl_d5 else "js_rendered_page_no_direct_file_url", "filenames_detected": fnames, "files": dl_d5}
    except Exception as exc:
        out["D5"] = {"status": f"error: {exc}"}

    reg = BASE_DIR / "data" / "registry" / "d3_d5_result.json"
    reg.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
