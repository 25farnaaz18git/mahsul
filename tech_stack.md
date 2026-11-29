# maḥṣūl (محصول) — Technology Stack, Datasets, ML Models & Architecture

## 1. System Overview
**maḥṣūl** is a full-stack precision agriculture platform for hydroponic and aeroponic farms, designed for farmers in water-scarce regions (with built-in Saudi Arabian regional intelligence and English, Hindi, and Arabic + RTL support).

---

## 2. Frontend Stack

| Technology | Version | Why It Is Used |
|---|---|---|
| **React** | `^19.1.1` | Component-based UI for interactive dashboards, charts, and analytical engines |
| **TypeScript** | `~5.9.2` | Strict static typing across API contracts, observation models, and engine panels |
| **Vite** | `^7.1.0` | Fast HMR dev server and optimized production bundler (`tsc --noEmit && vite build`) |
| **Tailwind CSS** | `^3.4.17` | Utility-first styling paired with custom glassmorphism stylesheets (`glass.css`, `intelligence.css`) |
| **TanStack React Query** | `^5.85.0` | Caching, background refetching, and cross-page invalidation (`["api"]`) after CSV/photo/manual uploads |
| **React Router** | `^7.9.0` | Client-side routing across Dashboard, HydroTwin, 6 AI Engines, AgriCopilot, Data Entry, and Reports |
| **Recharts** | `^3.2.0` | Interactive time-series, area, bar, and anomaly threshold charts for historical crop & regional data |
| **Framer Motion / GSAP / Lenis** | `^12.23` / `^3.13` / `^1.3` | Smooth gauge animations, page transitions, and landing-page scroll choreography |
| **i18next & react-i18next** | `^25.5` / `^16.0` | Full localization in **English (`en`)**, **Hindi (`hi`)**, and **Arabic (`ar` with RTL)** |
| **Lucide React & Radix UI** | `^0.545` / `^1.3` | Consistent agricultural iconography and accessible slider controls |
| **read-excel-file** | `^6.0.1` | Client-side `.xlsx` parsing into CSV before upload |
| **Firebase Web SDK** | `^12.0.0` | User authentication and ID token retrieval for secure API requests |

---

## 3. Backend Stack

| Technology | Version | Why It Is Used |
|---|---|---|
| **Python & Flask** | `3.11+` / `Flask 3.1.0` | Lightweight, modular REST API (`/api/v1/*`) with Blueprint separation per domain |
| **Waitress / Werkzeug** | `3.0.2` / `3.1.3` | WSGI serving and development auto-reload |
| **Pydantic & pydantic-settings** | `2.10.4` / `2.7.0` | Environment configuration validation (`.env`) and schema hygiene |
| **SQLAlchemy & Flask-SQLAlchemy** | `2.0.36` / `>=3.1.1` | ORM for farms, crop cycles, observations, resource events, alerts, and analysis runs |
| **GeoAlchemy2 & Alembic** | `0.15.2` / `1.14.0` | PostGIS spatial column support and schema migrations |
| **Pandas, NumPy, SciPy** | `2.2.3` / `1.26.4` / `1.14.1` | CSV ingestion, unit normalization, deterministic water/health math, and ML feature prep |
| **scikit-learn & Joblib** | `1.5.2` / `1.4.2` | Training, serializing, and running the Ridge Regression biomass model |
| **Google Gen AI SDK (`google-genai`)** | `>=1.0.0` | Powers **AgriCopilot**, **crop photograph visual analysis**, **meter OCR**, and **natural-language extraction** using `gemini-3-flash-preview` with centralized multi-key rotation, cooldowns, and response caching (`gemini_manager.py`) |
| **Pillow & OpenCV** | `11.1.0` / `4.10.0.84` | Image preprocessing for crop and meter photographs |
| **pytest** | `8.3.4` | Automated backend unit and API integration test suite (105 tests) |

---

## 4. Authentication & Authorization

- **Provider:** **Firebase Authentication** (Frontend `firebase` Web SDK + Backend `firebase-admin==6.6.0`).
- **How It Works:**
  - Users sign in on the frontend via Firebase Auth (email/password or Google).
  - Every API request attaches `Authorization: Bearer <Firebase ID Token>`.
  - Backend decorators (`@require_auth` and `@require_farm_access` in `app/core/firebase_auth.py`) verify the JWT signature against Google's public keys, map the Firebase UID to a `User` record, and enforce **farm-level membership isolation** (`FarmMember` table) and role-based access (`farmer`, `administrator`).
  - No unauthenticated access is permitted on farm, observation, analytics, media, or chat endpoints.

---

## 5. Databases & Why They Are Used

- **PostgreSQL 18 + PostGIS 3.6 (`mahsul_db`):**
  - **Why PostgreSQL:** Provides strict ACID relational integrity across `farms`, `crop_cycles`, `observations`, `resource_events`, `harvests`, `csv_import_jobs`, `analysis_runs`, `alerts`, `recommendations`, `interventions`, and `chat_messages`. Time-stamped observations are indexed by `(farm_id, cycle_id, parameter, observed_at)` to keep historical queries accurate without mixing farms or cycles.
  - **Why PostGIS:** Stores and queries geospatial coordinates for Saudi regional reference stations (latitude, longitude, elevation) used by **GeoSense AI**.

---

## 6. Datasets Used (and Why)

All scientific benchmarks and regional references are registered in `DatasetRegistry` (`mahsul_db`) and `Backend/data/staged/`:

| ID | Dataset | DOI / Source | Rows | Why It Is Used |
|---|---|---|---|---|
| **D3** | University of Bologna Water-Use Efficiency in Vertical Farms | `amsacta.unibo.it/id/eprint/8155/` | 22 | Provides real vertical-farm WUE benchmarks (g FW / L H2O, with and without water recovery) in **AquaGenome / AquaOptimizer** |
| **D4** | University of Liverpool Red Batavia Nutrient Ratio Experiment | `10.5281/zenodo.17794636` | 385 | Trains and validates the **YieldSense AI** hydroponic lettuce biomass regression model |
| **D5** | Aeroponics Yield Dataset (Mendeley) | `10.17632/wmyktpx9hv.1` | — | Reference catalog entry for aeroponic crop yield context |
| **D7** | Aeroponic Lettuce Airflow Trial (Mendonca et al. 2025) | `10.5281/zenodo.21300353` | 55 | Provides aeroponic chamber microclimate ANOVA summaries (mean air temp, RH, VPD) when **YieldSense** encounters aeroponic systems |
| **REG-CLIMATE-01** | Saudi 6-City Historical Daily Climate (2016–2025, Open-Meteo) | Open-Meteo Archive | 21,918 | Powers **GeoSense AI** historical temperature, humidity, VPD, ET0, and extreme-heat (`≥ 40 °C`) analysis across Riyadh, Jeddah, Dammam, Abha, Tabuk, and Hail |
| **REG-AQ-01** | Saudi 6-City Air Quality & Dust | Regional Archive | 13,968 | Powers **GeoSense AI** PM2.5, PM10, dust, ozone, NO2, and SO2 charts |
| **REG-WATER-01** | Eastern Province Groundwater Quality Statistics | `10.1038/s41598-024-70610-4` (Nature Sci Rep 2024) | 12 | Regional groundwater chemistry reference cards in **GeoSense AI** |
| **REG-WATER-02** | Drinking Water Quality in the Kingdom of Saudi Arabia | KAUST HSE 2024 | — | Regional municipal water reference context in **GeoSense AI** |

> **Honesty & Provenance Rule:** Regional reference datasets are explicitly separated from live greenhouse sensor measurements and are never displayed as farm sensor readings.

---

## 7. Machine Learning Models & Analytical Engines

### Trained ML Model (`YieldSense AI`)
- **Model ID:** `hydroponics_lettuce_biomass` (`v1.0.0`)
- **Algorithm:** **Ridge Regression (`alpha = 10`)** (`scikit-learn`), serialized with `joblib`.
- **Target:** `yield_component_fw_g` (fresh biomass in `g/plant`).
- **Features:** `longest_leaf_mm`, `widest_leaf_mm`, `head_width_mm`, `leaf_number`, `treatment`.
- **Validation Strategy:** Grouped holdout by `tower_id` (`seed=42`, `n_train=303`, `n_test=82`, `27` tower groups with `6` held out) to prevent data leakage across plants in the same tower.
- **Evaluated Metrics:**
  - `R² = 0.6178` (vs. mean baseline `R² = -0.0082`)
  - `MAE = 5.806 g` (vs. mean baseline `9.974 g`)
  - `RMSE = 7.661 g` (vs. mean baseline `12.442 g`)
- **Why Ridge Regression Was Chosen:** With `303` training samples and correlated leaf morphology measurements (`longest_leaf_mm`, `widest_leaf_mm`, `head_width_mm`), L2 regularization (`alpha=10`) prevents overfitting and produces stable, interpretable predictions without hallucinating non-linear extrapolation.
- **Strict Domain Policy:** Validated **only** for hydroponic Red Batavia lettuce (`age_days` 1–35). For unsupported crops (e.g., basil, tomato) or aeroponics, the engine honestly returns `out_of_domain` / `insufficient_data` instead of fabricating predictions.

### Deterministic & Rule-Based Analytical Engines
- **CropGuard AI:** Rule-based 0–100 health index (`ph` 20%, `ec` 25%, `water_temp` 20%, `reservoir_volume_current` 15%, `pump_status`/`mist_status` 10%, `dli` 10%) separated from measurement coverage (`coverage_pct`), plus historical anomaly detection.
- **GrowthSense AI:** Matches crop and growth stage against sourced `CropProfile` target bands (`min`, `target`, `max`) in PostgreSQL.
- **AquaGenome & AquaOptimizer:** Closed-boundary water and nutrient accounting (`freshwater_in_l`, `discharged_l`, `recovered_l`, `unaccounted_loss_l`, `water_l_per_kg`) and bounded grid-search optimization over sourced crop target bands.
- **FarmLab:** Deterministic what-if constraint checker comparing baseline recorded usage against proposed water budget, plant count, water price, target EC, and target solution temperature.
- **GeoSense AI:** Regional climate, water-quality, air-quality, crop suitability scoring, and city-to-city comparison across 6 Saudi cities.

---

## 8. ElevenLabs Voice AI Integration

- **Service:** `Backend/app/services/voice_service.py` + `Frontend/src/components/voice/` + `Tour.tsx`
- **Text-to-Speech (TTS):**
  - Uses **ElevenLabs `eleven_flash_v2_5`** model via `POST /api/v1/voice/synthesize` and `/api/v1/voice/mascot/scripts`.
  - Configured with premade multilingual voices for **Arabic (`ar`)**, **Hindi (`hi`)**, and **English (`en`)** so farmers can listen to **AgriCopilot** replies and guided tour narration in their preferred language.
  - Falls back to the browser's built-in `window.speechSynthesis` if ElevenLabs is unavailable.
- **Speech-to-Text (STT):**
  - Wired to **ElevenLabs `scribe_v2`** via `POST /api/v1/media/transcribe` with per-user rate limiting and audio duration caps (`MAX_AUDIO_UPLOAD_MB=15`, `max_audio_duration_sec=60`).
  - Automatically falls back to the browser's native **`SpeechRecognition` API** (supporting `en-US`, `ar-SA`, `hi-IN`) if the ElevenLabs API key lacks STT permissions.

---

## 9. Hosting & Deployment (Render)

- **Hosting Platform:** **Render**
  - **Backend Web Service:** Python Flask app served via `waitress` / WSGI (`Backend/run.py`), connected to Render Managed PostgreSQL (with PostGIS enabled) via `DATABASE_URL`.
  - **Frontend Static Site:** Vite production bundle (`Frontend/dist` built via `npm run build`), configured with `VITE_API_BASE_URL` pointing to the Render backend URL and Firebase Web SDK environment variables.
  - **Environment Secrets:** Stored in Render Environment Groups (Firebase Admin credentials, Gemini API keys `GEMINI_API_KEY_1..3`, ElevenLabs API key, `ALLOWED_ORIGINS` for CORS).
