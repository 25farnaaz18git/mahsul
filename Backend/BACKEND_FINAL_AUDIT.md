# MAḤṢŪL — Final Backend Audit & Readiness Report
> **Date:** 2026-11-29  
> **Project:** maḥṣūl (محصول) — Smarter Hydroponics & Aeroponics for Water-Scarce Regions  
> **Stack:** Python 3.14 · Flask · PostgreSQL 18 + PostGIS 3.6 · Firebase Admin SDK · Google Gemini · ElevenLabs Voice AI  

---

## 1. Executive Summary

The maḥṣūl backend has been audited end-to-end across database integrity, route completeness, analytical engine correctness, RAG grounding, Gemini multi-key failover, Voice AI integration, and automated testing.

- **Database:** Exclusively connected to `mahsul_db` with PostGIS 3.6 (`34` tables, `60` registered routes across `15` blueprints). No other local databases (`hackwave_db`, `mine_monitoring`) were touched.
- **Climate Row Discrepancy Resolved:** The `109,590` rows in `regional_climate` represent `21,918` daily date records (`3,653` distinct dates from `2016-01-01` to `2025-12-31` across `6` Saudi cities) × `5` climate metrics (`et0_fao_evapotranspiration`, `relative_humidity_2m_mean`, `temperature_2m_max`, `temperature_2m_min`, `vapour_pressure_deficit_max`) in normalized tall format. Zero duplicate rows.
- **AI & RAG:** Lightweight PostgreSQL + curated research RAG (`app/services/rag_service.py`) and thread-safe Gemini multi-key manager (`app/services/gemini_manager.py`) are implemented with strict farm-level authorization, prompt-injection sanitization, per-user rate limiting, response caching, and deterministic local fallback.
- **Automated Tests:** `105/105` pytest unit & integration tests, `14/14` voice unit tests, and `13/13` E2E smoke tests pass.

---

## 2. Feature & Engine Status Table

| Component | Status | Notes |
|---|---|---|
| **Core Flask API & Auth** | Fully Implemented | Firebase Admin SDK verified for `mahsul-d3f9d`; strict farm ownership isolation via `require_auth` & `require_farm_access`. |
| **GeoSense AI** | Fully Implemented | Regional climate (`109,590` rows), 6 Saudi cities, water chemistry profiles (`2` Eastern Province profiles), regional comparison, climate replay, and relocation simulation. Clearly distinguishes regional references from farm measurements. |
| **GrowthSense AI** | Fully Implemented | `32` crop profiles with dynamic pH, EC, and temperature targets by crop, growth stage, and system type. |
| **CropGuard AI** | Fully Implemented | Health scoring, z-score anomaly detection, diagnostic reasoning, alert & recommendation persistence. Never fabricates a perfect score when measurements are missing. |
| **YieldSense AI** | Fully Implemented | Trained Ridge Regression (`alpha=10`, `R²=0.6178`) on D4 Liverpool Red Batavia lettuce (`385` rows). Abstains (`insufficient_data`) when morphological features are missing and returns `out_of_domain` for non-lettuce crops. |
| **AquaOptimizer** | Fully Implemented | Water balance, WUE vs. D3 Bologna vertical farm benchmarks (`22` rows), cost & reuse accounting, and budget-aware recommendations. Does not convert EC directly to nutrient mass without supporting evidence. |
| **FarmLab** | Fully Implemented | What-if scenario simulations (`scenario_runs`) and multi-objective optimization (`optimization_runs`) with constraint violation checks. |
| **AgriCopilot & RAG** | Fully Implemented & Live Verified | Structured dict responses (`message`, `summary`, `recommended_actions`, `sources`, `limitations`, `speech_text`, `response_mode`), Markdown stripped, PostgreSQL + curated research RAG with prompt-injection filtering. Live verified in **EN, AR, and HI** against `gemini-3-flash-preview`. |
| **Gemini Multi-Key Manager** | Fully Implemented & Live Verified | Supports `GEMINI_API_KEY_1/2/3` + legacy `GEMINI_API_KEY` (`v1beta` / `gemini-3-flash-preview`), per-key `genai.Client` connection pooling, `GEMINI_THINKING_BUDGET=64`, `max_output_tokens=450` for chat, 20 req/60s per-user rate limit, 120s cache (`0.0235s` cache hit), farm-observation invalidation, bounded backoff, shared-quota cooldown, and key failover on `429`. *(Note: `45.90s` Hindi test latency was `42.40s` cold TCP socket connect + `1.73s` Gemini inference).* |
| **ElevenLabs Voice AI (TTS/STT)** | Blocked by Provider Plan/Permissions | Endpoints (`POST /api/v1/voice/synthesize`, `POST /api/v1/media/transcribe`), validation, retry logic, and 14 mascot scripts (`EN`/`AR`/`HI`) are implemented. Live TTS returns HTTP `402` (Voice Library requires paid plan); live STT returns HTTP `401` (key missing `speech_to_text` permission). |
| **Adaption Labs Dataset** | **Imported & Evaluated** | `1,000` synthetic Q&A pairs (`372` AR, `355` EN, `273` HI) from `data/synthetic/adaption/saudi_hydroponics_qa.csv` imported into `adaption_labs_records` (`0` rejected, `0` duplicates on re-import). Strictly isolated from RAG `sources` and `YieldSense` training. Evaluated via [evaluate_adaption_labs.py](file:///c:/Users/sabih/OneDrive/Desktop/Datanyx2026/Backend/scripts/evaluate_adaption_labs.py). |
| **Regional Air Quality** | **Fully Implemented & Live** | `GET /api/v1/regions/<region_id>/air-quality` implemented; `regional_air_quality` table has **83,729 metric rows** (13,968 hourly timestamps × 6 metrics: pm25, pm10, ozone, no2, so2, dust across 6 cities). Atlas layer `air` returns 6 feature points. |

---

## 3. Database Verification (`mahsul_db`)

Connected exclusively to `mahsul_db` (PostgreSQL 18 + PostGIS 3.6). Total tables: **34**.

| Table | Row Count | Notes |
|---|---|---|
| `regional_climate` | 109,590 | 6 cities × 3,653 dates × 5 metrics (2016–2025) |
| `spatial_ref_sys` | 8,500 | PostGIS spatial reference definitions |
| `crop_profiles` | 32 | Crop & stage agronomic targets |
| `dataset_registry` | 8 | Provenance & license tracking |
| `regions` | 6 | Saudi administrative/agricultural regions |
| `regional_locations` | 6 | Abha, Dammam, Hail, Jeddah, Riyadh, Tabuk |
| `water_source_profiles` | 2 | Eastern Province groundwater references |
| `model_registry` | 1 | `hydroponics_lettuce_biomass` (Ridge `alpha=10`) |
| `regional_air_quality` | **83,729** | **13,968 hourly rows × 6 metrics (pm25, pm10, ozone, no2, so2, dust) across 6 cities** |
| `adaption_labs_records` | **1,000** | Synthetic Q&A pairs (`ar: 372`, `en: 355`, `hi: 273`); evaluation-only, isolated from RAG/ML |
| User/Farm operational tables (`farms`, `observations`, `alerts`, etc.) | 0 | Clean state; populated on user activity & E2E tests |

---

## 4. Registered Datasets & ML Models

### Datasets (`dataset_registry`: 8)
1. **Saudi 6-City Historical Daily Climate (2016-2025)** — `21,918` date-city rows (`109,590` metric rows), CC BY 4.0 (Open-Meteo)
2. **Saudi 6-City Air Quality & Dust** — `13,968` hourly rows ingested → `83,729` metric rows in `regional_air_quality`, CC BY 4.0 (Open-Meteo)
3. **University of Liverpool Red Batavia Nutrient Ratio Experiment (D4)** — `385` rows, CC BY 4.0
4. **Aeroponic Lettuce Airflow Trial — Mendonca et al. (D7)** — `55` rows, CC BY 4.0 *(microclimate reference only)*
5. **University of Bologna Water-Use Efficiency in Vertical Farms (D3)** — `22` rows, CC BY 4.0
6. **Eastern Province Groundwater Quality Statistics** — `12` rows, CC BY 4.0 (Nature Sci Rep 2024)
7. **Aeroponics Yield Dataset (Mendeley)** — pending manual browser download
8. **Drinking Water Quality in the Kingdom of Saudi Arabia (KAUST HSE 2024)** — pending manual PDF extraction

### ML Models (`model_registry`: 1)
- **`hydroponics_lettuce_biomass`**: Ridge Regression (`alpha=10`), `R² = 0.6178`, features: `longest_leaf_mm`, `widest_leaf_mm`, `head_width_mm`, `leaf_number`, `treatment`.

---

## 5. Verification & Test Results

| Suite | Result | Scope & Conditions |
|---|---|---|
| `pytest tests/ -v` | **105 / 105 PASS** | Unit & integration tests covering engines, validation, `gemini_manager` (including `429` failover), `rag_service`, `ai_service`, and Flask smoke checks (Gemini API mocked in unit tests). |
| `scripts/run_voice_unit_tests.py` | **14 / 14 PASS** | Language normalization, Markdown-to-speech stripping, audio upload validation, rate limiting, and TTS input bounds (no network). |
| `scripts/run_e2e_smoke.py` | **13 / 13 PASS** | Real PostgreSQL `mahsul_db`, real Firebase Admin SDK initialization, HTTP endpoint auth enforcement, and mascot/voice validation (mocked Firebase user token for authenticated route checks). |
| **Live Firebase Admin SDK** | **PASS** | Initialized for `mahsul-d3f9d`; rejects invalid JWTs with HTTP `401`. |
| **Live Gemini API (`gemini-3-flash-preview`, `v1beta`)** | **PASS** | All 3 keys configured & healthy. Live verified: `generate_copilot_reply` (**EN, AR, HI** — Devanagari output, RAG-grounded, no Markdown), cache hit (`0.0235s`), `invalidate_farm_cache` cache miss, `extract_observations_from_text`, `analyze_crop_image` (lettuce — 6 visible observations, chlorosis detected, growth stage identified), and `analyze_meter_image` (pH 6.18 high-confidence, EC 1.62 mS/cm, temp 21.4°C). |
| **Live ElevenLabs API** | **BLOCKED** | `/v1/voices` returns `200`; TTS returns `402` (`paid_plan_required`); STT returns `401` (`missing_permissions: speech_to_text`). |

---

## 6. Known Blockers & Next Actions

1. **ElevenLabs Subscription & Key Permissions:** Enable `speech_to_text` on the ElevenLabs API key (ElevenLabs dashboard → Speech tab → API Keys → enable speech_to_text) for Scribe v2 STT. For TTS, upgrade to a plan that includes Voice Library voices, or switch to a default ElevenLabs voice that works on the free tier.
2. **Pending External Datasets:** D1 (`742 MB` archive, requires approval), D5 Mendeley (manual download), and KAUST PDF (manual extraction).

> [!NOTE]
> `regional_air_quality` (`83,729` rows) and **Adaption Labs (`1,000` synthetic Q&A rows)** are **loaded and verified**. Adaption Labs offline evaluation (`1,000` rows: `914` strict formatting pass, `936/937` scientific unit preservation) and 9-question live Gemini sample evaluation (`7/9` live Gemini pass, `2/9` graceful `429` `local_fallback`, `5.73s` avg latency, `1.75s–3.41s` warm pooled latency) are saved in `reports/evaluation/adaption_labs_eval.json`.
