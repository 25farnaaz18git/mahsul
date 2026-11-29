#!/usr/bin/env python
"""
maḥṣūl — Lightweight AgriCopilot Evaluation using Adaption Labs Synthetic Dataset
Runs:
  1. Offline deterministic checks across all 1,000 rows in adaption_labs_records
  2. Live Gemini AgriCopilot evaluation on 9 representative questions (3 EN, 3 AR, 3 HI)
     covering hydroponic/aeroponic troubleshooting, water/nutrient management,
     and Saudi regional scenarios.

Synthetic records are used ONLY as evaluation inputs — never mixed into RAG
scientific sources or ML yield training.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.database.connection import db
from app.services.ai_service import (
    build_speech_text,
    format_farmer_response_text,
    generate_copilot_reply,
)
from app.services.rag_service import detect_agricultural_intent, sanitize_untrusted_text

REPORT_PATH = Path(__file__).resolve().parent.parent / "reports" / "evaluation" / "adaption_labs_eval.json"


def _has_script(text_val: str, lang: str) -> bool:
    if lang == "ar":
        return len(re.findall(r"[\u0600-\u06FF]", text_val)) >= 10
    if lang == "hi":
        return len(re.findall(r"[\u0900-\u097F]", text_val)) >= 10
    return len(re.findall(r"[A-Za-z]", text_val)) >= 15


def _has_raw_markdown(text_val: str) -> bool:
    return bool(re.search(r"(^|\n)\s{0,3}#{1,6}\s+|\*\*|__|```|`", text_val or ""))


def _extract_city_hint(prompt_text: str) -> str:
    low = prompt_text.lower()
    for city in ("Riyadh", "Jeddah", "Dammam", "Abha", "Hail", "Tabuk"):
        if city.lower() in low:
            return city
    if "الرياض" in prompt_text:
        return "Riyadh"
    if "جدة" in prompt_text:
        return "Jeddah"
    if "الدمام" in prompt_text:
        return "Dammam"
    return "Riyadh"


def run_offline_checks() -> dict:
    rows = db.session.execute(
        text(
            "SELECT id, instruction, response, language, category, crop, system_type "
            "FROM adaption_labs_records ORDER BY id"
        )
    ).fetchall()

    total = len(rows)
    lang_counts: dict[str, int] = {}
    intent_counts: dict[str, int] = {}
    clean_format_ok = 0
    unit_preserved_ok = 0
    unit_total = 0

    for r in rows:
        lang = r.language
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
        intent = detect_agricultural_intent(r.instruction)
        intent_counts[intent] = intent_counts.get(intent, 0) + 1

        sanitized_q = sanitize_untrusted_text(r.instruction, 1200)
        formatted_a = format_farmer_response_text(r.response)
        speech_a = build_speech_text(r.response)
        if sanitized_q and formatted_a and speech_a and not _has_raw_markdown(formatted_a):
            clean_format_ok += 1

        if re.search(r"\bpH\b|mS/cm|°C", r.response, re.I):
            unit_total += 1
            if re.search(r"\bpH\b|mS/cm|°C", formatted_a, re.I):
                unit_preserved_ok += 1

    return {
        "total_records": total,
        "language_distribution": lang_counts,
        "detected_intents": intent_counts,
        "formatting_and_sanitization_pass": clean_format_ok,
        "scientific_units_preserved": f"{unit_preserved_ok}/{unit_total}",
    }


def select_representative_sample() -> list[dict]:
    """Select 9 diverse questions (3 en, 3 ar, 3 hi) across categories."""
    sample: list[dict] = []
    targets = [
        ("en", "ph_ec"),
        ("en", "water_management"),
        ("en", "aeroponics"),
        ("ar", "ph_ec"),
        ("ar", "climate"),
        ("ar", "water_management"),
        ("hi", "ph_ec"),
        ("hi", "climate"),
        ("hi", "nutrient"),
    ]
    used_ids: set[str] = set()
    for lang, cat in targets:
        row = db.session.execute(
            text(
                "SELECT id::text, instruction, language, category, crop, system_type "
                "FROM adaption_labs_records "
                "WHERE language = :lang AND category = :cat AND length(instruction) <= 500 "
                "ORDER BY id LIMIT 1"
            ),
            {"lang": lang, "cat": cat},
        ).fetchone()
        if row is None or row.id in used_ids:
            row = db.session.execute(
                text(
                    "SELECT id::text, instruction, language, category, crop, system_type "
                    "FROM adaption_labs_records "
                    "WHERE language = :lang AND length(instruction) <= 500 "
                    "ORDER BY id LIMIT 1"
                ),
                {"lang": lang},
            ).fetchone()
        if row is not None:
            used_ids.add(row.id)
            sample.append(
                {
                    "id": row.id,
                    "instruction": row.instruction,
                    "language": row.language,
                    "category": row.category,
                    "crop": row.crop or "lettuce",
                    "system_type": row.system_type or "hydroponics",
                    "city": _extract_city_hint(row.instruction),
                }
            )
    return sample


def run_live_sample_eval(sample: list[dict]) -> dict:
    results: list[dict] = []
    for idx, item in enumerate(sample, start=1):
        t0 = time.monotonic()
        reply = generate_copilot_reply(
            user_text=item["instruction"],
            farm_context={
                "crop": item["crop"],
                "system_type": item["system_type"],
                "city": item["city"],
            },
            analytics_snapshot=None,
            history=[],
            language=item["language"],
            user_id="00000000-0000-0000-0000-000000000001",
            farm_id=f"00000000-0000-0000-0000-{idx:012d}",
        )
        elapsed = round(time.monotonic() - t0, 2)
        msg = reply.get("message", "")
        sources = [s.get("title", "") for s in reply.get("sources", [])]

        checks = {
            "gemini_mode": reply.get("response_mode") == "gemini",
            "language_script_ok": _has_script(msg, item["language"]),
            "no_raw_markdown": not _has_raw_markdown(msg) and not _has_raw_markdown(reply.get("speech_text", "")),
            "speech_text_non_empty": bool(reply.get("speech_text", "").strip()),
            "rag_sources_present": len(sources) > 0,
            "synthetic_isolated_from_rag": all("adaption" not in s.lower() for s in sources),
        }
        results.append(
            {
                "id": item["id"],
                "language": item["language"],
                "category": item["category"],
                "crop": item["crop"],
                "system_type": item["system_type"],
                "city": item["city"],
                "elapsed_sec": elapsed,
                "response_mode": reply.get("response_mode"),
                "sources": sources,
                "checks": checks,
                "all_passed": all(checks.values()),
                "reply_preview": msg[:180],
            }
        )
        print(
            f"[{idx}/{len(sample)}] lang={item['language']} cat={item['category']} "
            f"mode={reply.get('response_mode')} elapsed={elapsed}s pass={all(checks.values())}"
        )

    passed = sum(1 for r in results if r["all_passed"])
    return {
        "sample_size": len(results),
        "passed": passed,
        "avg_elapsed_sec": round(sum(r["elapsed_sec"] for r in results) / max(1, len(results)), 2),
        "cases": results,
    }


def main() -> None:
    app = create_app()
    with app.app_context():
        print("=== 1. Offline Deterministic Evaluation (1,000 Adaption Labs Records) ===")
        offline = run_offline_checks()
        print(json.dumps(offline, indent=2, ensure_ascii=False))

        print("\n=== 2. Live Gemini AgriCopilot Sample Evaluation (9 Representative Questions) ===")
        sample = select_representative_sample()
        live = run_live_sample_eval(sample)

        report = {
            "dataset": "saudi_hydroponics_qa.csv (Adaption Labs synthetic)",
            "offline_evaluation": offline,
            "live_gemini_evaluation": live,
        }
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nSaved evaluation report to {REPORT_PATH}")
        print(f"Live summary: {live['passed']}/{live['sample_size']} passed | avg_latency={live['avg_elapsed_sec']}s")


if __name__ == "__main__":
    main()
