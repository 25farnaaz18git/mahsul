#!/usr/bin/env python
"""
maḥṣūl — Adaption Labs Synthetic Dataset Importer
Validates and imports synthetic Q&A/instruction records into mahsul_db.

SAFETY GUARDS:
  - Verifies current_database() == 'mahsul_db' before any write.
  - Synthetic data is stored in adaption_labs_records table ONLY.
  - Never overwrites or modifies verified scientific research tables.
  - Personally identifying patterns are stripped before import.
  - Dry-run mode validates without writing.

Usage:
    python scripts/import_adaption_labs.py <file> [--dry-run] [--batch-size 200]

Supported formats:
    JSON array:  [{"instruction": "...", "response": "...", "language": "ar", "category": "ph_ec"}, ...]
    JSONL:       one JSON object per line (same keys)
    CSV:         headers: instruction (or question), response (or answer), language, category

Required fields per record:
    instruction | question  — the farmer question / input
    response    | answer    — the assistant response
    language                — ar | hi | en
    category                — one of VALID_CATEGORIES

Optional fields:
    source_id   — provenance label (e.g. "adaption_labs_v1")
    difficulty  — easy | medium | hard
    crop        — crop name hint (e.g. lettuce)
    system_type — hydroponics | aeroponics | nft | dwc
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_LANGUAGES = {"ar", "hi", "en"}

VALID_CATEGORIES = {
    "ph_ec",
    "water_management",
    "yield",
    "climate",
    "crop_stage",
    "nutrient",
    "disease_pest",
    "equipment",
    "general",
    "aeroponics",
    "hydroponics",
}

VALID_DIFFICULTIES = {"easy", "medium", "hard", ""}

MAX_INSTRUCTION_LEN = 1200
MAX_RESPONSE_LEN = 16000
MAX_SOURCE_ID_LEN = 100

# PII pattern: naive heuristics for phone, email, national ID
_PII_RE = re.compile(
    r"(\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b"       # email
    r"|\b\+?[0-9][\s\-()]{0,2}){9,15}"        # phone-like (9-15 digits)
    r"|\b\d{9,12}\b",                           # long numeric ID
    re.IGNORECASE,
)

# Injection patterns that must not enter the system prompt context
_INJECTION_RE = re.compile(
    r"(ignore previous|system prompt|you are now|</?(system|user|assistant)>|<\|im_start\|>)",
    re.IGNORECASE,
)

logger = logging.getLogger("import_adaption_labs")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")


# ---------------------------------------------------------------------------
# PII / injection sanitization
# ---------------------------------------------------------------------------

def _strip_pii(text: str) -> str:
    return _PII_RE.sub("[REDACTED]", text or "")


def _strip_injection(text: str) -> str:
    return _INJECTION_RE.sub("[FILTERED]", text or "")


def sanitize_field(text: str) -> str:
    return _strip_injection(_strip_pii(text))


# ---------------------------------------------------------------------------
# Record normalization & validation
# ---------------------------------------------------------------------------

class ValidationError(Exception):
    pass


def _infer_language(instruction: str, response: str) -> str:
    """Infer 'ar', 'hi', or 'en' from explicit metadata or Unicode script."""
    meta_match = re.search(
        r"(?:Language|\"language\")\s*[:=]\s*\"?(Arabic|Hindi|English|ar|hi|en)\b",
        instruction,
        re.IGNORECASE,
    )
    if meta_match:
        val = meta_match.group(1).lower()
        return {"arabic": "ar", "hindi": "hi", "english": "en"}.get(val, val)

    def _counts(txt: str) -> tuple[int, int, int]:
        return (
            len(re.findall(r"[\u0600-\u06FF]", txt)),
            len(re.findall(r"[\u0900-\u097F]", txt)),
            len(re.findall(r"[A-Za-z]", txt)),
        )

    ar_p, hi_p, en_p = _counts(instruction)
    if ar_p > 10 and ar_p >= hi_p:
        return "ar"
    if hi_p > 10 and hi_p >= ar_p:
        return "hi"
    ar_c, hi_c, en_c = _counts(response)
    if ar_c >= hi_c and ar_c > 15:
        return "ar"
    if hi_c >= ar_c and hi_c > 15:
        return "hi"
    if en_p > 10 or en_c > 15:
        return "en"
    return ""


def _infer_category(instruction: str, response: str) -> str:
    text = f"{instruction} {response[:400]}".lower()
    if any(k in text for k in ("ph", "ec", "salinity", "حموضة", "توصيل", "पीएच")):
        return "ph_ec"
    if any(k in text for k in ("aeropon", "هوائية", "एयरोपोनिक")):
        return "aeroponics"
    if any(k in text for k in ("water", "desalin", "ro ", "irrigation", "مياه", "पानी")):
        return "water_management"
    if any(k in text for k in ("climate", "heat", "humidity", "temp", "حرارة", "رطوبة", "तापमान")):
        return "climate"
    if any(k in text for k in ("nutrient", "nitrogen", "calcium", "magnesium", "مغذي", "पोषक")):
        return "nutrient"
    if any(k in text for k in ("rot", "pythium", "chlorosis", "pest", "disease", "تعفن", "اصفرار", "रोग")):
        return "disease_pest"
    if any(k in text for k in ("yield", "harvest", "biomass", "إنتاج", "उपज")):
        return "yield"
    if any(k in text for k in ("stage", "vegetative", "flowering", "seedling", "إزهار", "चरण")):
        return "crop_stage"
    if any(k in text for k in ("hydropon", "nft", "dwc", "هيدروبون", "الزراعة المائية", "हाइड्रोपोनिक")):
        return "hydroponics"
    return "general"


def _infer_crop(instruction: str) -> str:
    text = instruction.lower()
    for crop in ("lettuce", "tomato", "cucumber", "strawberry", "pepper", "spinach", "basil", "mint", "eggplant", "radish"):
        if crop in text:
            return crop
    if "طماطم" in text or "टमाटर" in text:
        return "tomato"
    if "خس" in text or "लेट्यूस" in text or "सलाद" in text:
        return "lettuce"
    if "خيار" in text or "खीर" in text:
        return "cucumber"
    if "فراولة" in text or "स्ट्रॉबेरी" in text:
        return "strawberry"
    return ""


def _infer_system_type(instruction: str) -> str:
    text = instruction.lower()
    if "aeropon" in text or "هوائية" in text or "एयरोपोनिक" in text:
        return "aeroponics"
    if "nft" in text:
        return "nft"
    if "dwc" in text or "deep water" in text:
        return "dwc"
    if "hydropon" in text or "هيدروبون" in text or "الزراعة المائية" in text or "हाइड्रोपोनिक" in text:
        return "hydroponics"
    return ""


def _normalize_record(raw: dict, line_num: int) -> dict:
    """Normalize field aliases and return a clean record dict."""
    instruction = (
        raw.get("instruction") or raw.get("question") or raw.get("enhanced_prompt") or ""
    ).strip()
    response = (
        raw.get("response") or raw.get("answer") or raw.get("enhanced_completion") or ""
    ).strip()
    language = (raw.get("language") or "").strip().lower().split("-")[0]
    if not language and instruction and response:
        language = _infer_language(instruction, response)
    category = (raw.get("category") or "").strip().lower()
    if not category and instruction:
        category = _infer_category(instruction, response)
    source_id = str(raw.get("source_id") or "adaption_labs_saudi_hydroponics_qa")[:MAX_SOURCE_ID_LEN]
    difficulty = (raw.get("difficulty") or "").strip().lower()
    crop = str(raw.get("crop") or _infer_crop(instruction))[:80]
    system_type = str(raw.get("system_type") or _infer_system_type(instruction))[:40]

    errors: list[str] = []

    if not instruction:
        errors.append("Missing 'instruction' / 'question' field")
    elif len(instruction) > MAX_INSTRUCTION_LEN:
        errors.append(f"'instruction' exceeds {MAX_INSTRUCTION_LEN} chars (got {len(instruction)})")

    if not response:
        errors.append("Missing 'response' / 'answer' field")
    elif len(response) > MAX_RESPONSE_LEN:
        errors.append(f"'response' exceeds {MAX_RESPONSE_LEN} chars (got {len(response)})")

    if language not in VALID_LANGUAGES:
        errors.append(f"Invalid language '{language}' — must be one of {sorted(VALID_LANGUAGES)}")

    if category not in VALID_CATEGORIES:
        errors.append(f"Invalid category '{category}' — must be one of {sorted(VALID_CATEGORIES)}")

    if difficulty and difficulty not in VALID_DIFFICULTIES:
        errors.append(f"Invalid difficulty '{difficulty}' — must be one of {sorted(VALID_DIFFICULTIES)}")

    if errors:
        raise ValidationError(f"Line {line_num}: " + "; ".join(errors))

    clean_instruction = sanitize_field(instruction)
    clean_response = sanitize_field(response)
    digest = hashlib.sha256(f"{clean_instruction}||{clean_response}".encode("utf-8")).hexdigest()
    return {
        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"adaption:{digest}")),
        "instruction": clean_instruction,
        "response": clean_response,
        "language": language,
        "category": category,
        "source_id": sanitize_field(source_id),
        "difficulty": difficulty or None,
        "crop": sanitize_field(crop) or None,
        "system_type": sanitize_field(system_type) or None,
        "imported_at": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# File parsing
# ---------------------------------------------------------------------------

def _parse_file(path: Path) -> Generator[tuple[int, dict], None, None]:
    """Yield (line_number, raw_record) tuples from JSON, JSONL, or CSV."""
    suffix = path.suffix.lower()

    if suffix == ".json":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise SystemExit("JSON file must contain a top-level array.")
        for i, record in enumerate(data, start=1):
            yield i, record

    elif suffix in (".jsonl", ".ndjson"):
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield i, json.loads(line)
                except json.JSONDecodeError as exc:
                    logger.warning("Line %d: JSON parse error: %s — skipped", i, exc)

    elif suffix == ".csv":
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, start=2):  # row 1 = header
                yield i, dict(row)

    else:
        raise SystemExit(f"Unsupported file format: {suffix}. Use .json, .jsonl, or .csv")


# ---------------------------------------------------------------------------
# Database operations
# ---------------------------------------------------------------------------

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS adaption_labs_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instruction     TEXT NOT NULL,
    response        TEXT NOT NULL,
    language        VARCHAR(5) NOT NULL CHECK (language IN ('ar', 'hi', 'en')),
    category        VARCHAR(50) NOT NULL,
    source_id       VARCHAR(100),
    difficulty      VARCHAR(10),
    crop            VARCHAR(80),
    system_type     VARCHAR(40),
    imported_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_al_language  ON adaption_labs_records (language);
CREATE INDEX IF NOT EXISTS idx_al_category  ON adaption_labs_records (category);
CREATE INDEX IF NOT EXISTS idx_al_source_id ON adaption_labs_records (source_id);
"""

INSERT_SQL = """
INSERT INTO adaption_labs_records
    (id, instruction, response, language, category,
     source_id, difficulty, crop, system_type, imported_at)
VALUES
    (%(id)s, %(instruction)s, %(response)s, %(language)s, %(category)s,
     %(source_id)s, %(difficulty)s, %(crop)s, %(system_type)s, %(imported_at)s)
ON CONFLICT (id) DO NOTHING;
"""


def _get_connection():
    """Get a psycopg connection using DATABASE_URL from environment."""
    db_url = os.environ.get("DATABASE_URL", "")
    if not db_url:
        raise SystemExit("DATABASE_URL environment variable is not set.")

    # Accept both psycopg2 and psycopg3 URLs; force psycopg3 (psycopg)
    db_url = re.sub(r"^postgresql\+psycopg[^:]*://", "postgresql://", db_url)
    db_url = re.sub(r"^postgres://", "postgresql://", db_url)

    try:
        import psycopg  # type: ignore
        conn = psycopg.connect(db_url)
        return conn
    except ImportError:
        pass

    try:
        import psycopg2  # type: ignore
        conn = psycopg2.connect(db_url)
        return conn
    except ImportError:
        raise SystemExit("No compatible PostgreSQL driver found. Install psycopg or psycopg2.")


def _verify_database(conn) -> None:
    """Hard guard: abort if not connected to mahsul_db."""
    with conn.cursor() as cur:
        cur.execute("SELECT current_database();")
        db_name = cur.fetchone()[0]
    if db_name != "mahsul_db":
        conn.close()
        raise SystemExit(
            f"SAFETY ABORT: Connected to '{db_name}', not 'mahsul_db'. "
            "This script must only run against mahsul_db."
        )


def _ensure_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()


def _write_batch(conn, batch: list[dict]) -> int:
    """Insert a batch; returns number of rows actually inserted."""
    if not batch:
        return 0
    inserted = 0
    with conn.cursor() as cur:
        for row in batch:
            cur.execute(INSERT_SQL, row)
            if cur.rowcount and cur.rowcount > 0:
                inserted += cur.rowcount
    conn.commit()
    return inserted


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import Adaption Labs synthetic dataset into mahsul_db."
    )
    parser.add_argument("file", help="Path to .json, .jsonl, or .csv dataset file")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Validate records without writing to the database"
    )
    parser.add_argument(
        "--batch-size", type=int, default=200,
        help="Number of records per INSERT batch (default: 200)"
    )
    parser.add_argument(
        "--skip-existing", action="store_true", default=True,
        help="Skip duplicate UUIDs silently (default: on)"
    )
    args = parser.parse_args()

    file_path = Path(args.file)
    if not file_path.is_file():
        raise SystemExit(f"File not found: {file_path}")

    # --- Load environment ---
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.is_file():
        with open(env_path, encoding="utf-8") as ef:
            for line in ef:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    os.environ.setdefault(k.strip(), v.strip())

    logger.info("Parsing: %s", file_path)
    logger.info("Mode: %s", "DRY-RUN (no writes)" if args.dry_run else "LIVE IMPORT")

    # --- Parse and validate all records ---
    validated: list[dict] = []
    rejected: list[tuple[int, str]] = []

    for line_num, raw in _parse_file(file_path):
        try:
            record = _normalize_record(raw, line_num)
            validated.append(record)
        except ValidationError as exc:
            rejected.append((line_num, str(exc)))

    logger.info("Parsed: %d valid, %d rejected", len(validated), len(rejected))

    if rejected:
        logger.warning("Rejected records:")
        for line_num, reason in rejected[:20]:
            logger.warning("  Line %d: %s", line_num, reason)
        if len(rejected) > 20:
            logger.warning("  ... and %d more", len(rejected) - 20)

    if args.dry_run:
        logger.info("DRY-RUN complete. No database changes made.")
        logger.info("Summary: %d would-be-inserted / %d rejected / %d total parsed",
                    len(validated), len(rejected), len(validated) + len(rejected))
        sys.exit(0)

    if not validated:
        logger.warning("No valid records to import. Exiting.")
        sys.exit(0)

    # --- Write to database ---
    conn = _get_connection()
    try:
        _verify_database(conn)
        _ensure_table(conn)
        logger.info("Table adaption_labs_records ready.")

        total_inserted = 0
        for start in range(0, len(validated), args.batch_size):
            batch = validated[start : start + args.batch_size]
            n = _write_batch(conn, batch)
            total_inserted += n
            logger.info("Inserted batch %d-%d (%d rows)",
                        start + 1, start + len(batch), n)

        logger.info("=" * 60)
        logger.info("Import complete.")
        logger.info("  Total parsed  : %d", len(validated) + len(rejected))
        logger.info("  Validated     : %d", len(validated))
        logger.info("  Inserted      : %d", total_inserted)
        logger.info("  Rejected      : %d", len(rejected))
        logger.info("=" * 60)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
