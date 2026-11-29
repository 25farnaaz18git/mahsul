# maḥṣūl (محصول) | Backend & Data Science Specification

**Version:** 2.0 • Hackathon implementation blueprint • Problem statement 1801

**Audience:** Backend developers, data scientists and ML engineers. Pair with `MAHSUL_FRONTEND.md`. These are proposed requirements, not a claim that the application or models have already been built.

## 1. Mission and scope

Build a software-only, farmer-friendly intelligence platform for hydroponic and aeroponic systems in water-scarce regions. Turn voice, text, crop photos, existing meter photos, external weather and research data into trustworthy decisions. Optimize marketable crop yield per litre of freshwater and per unit of nutrient input while respecting crop health and farm constraints. No custom sensors, ESP32, IoT hardware or compulsory CSV input. Existing meter readings are optional; outdoor weather and photos cannot measure reservoir pH, EC or water temperature.

The inspiration article is [Christian Science Monitor, Saudi Arabia hydroponic farms and food security](https://www.csmonitor.com/World/Middle-East/2026/0817/saudi-arabia-hydroponic-farms-food-security). Direct access returned HTTP 403 during preparation; requirements here are based on the user-provided problem scope and the independently documented research resources below.

### 1.1 Deliverables and priority

| Priority | Deliverable | Done when |
|---|---|---|
| P0 | Authentication, farm and crop-cycle records | Real user sessions; isolated farm data |
| P0 | Multimodal acquisition, confirmation and data quality | Chat text + image extraction + voice transcription produce validated observations |
| P0 | Research ETL and provenance | At least one real dataset processed; all sources registered |
| P0 | Feature engineering and descriptive/diagnostic/predictive/prescriptive analysis | A confirmed new record changes live analytics |
| P0 | Water/nutrient analytics, health score, yield estimate and scenario simulator | Computed outputs with units, data coverage and clear model limitations |
| P0 | Decision support and intervention feedback | Farmer can record an action and compare before/after |
| P1 | Multiple research adapters, trained yield model for hydroponics and aeroponics, benchmark analytics | Real held-out evaluation per supported method |
| P1 | Crop classification, advanced vision metrics, calibrated uncertainty, multilingual speech output | Validated independently; unsupported cases abstain |
| P2 | Offline sync, collaboration, automated retraining, larger image datasets | Only if MVP is stable |

Default demonstration crop: lettuce (NFT hydroponics). Support aeroponic lettuce through system-specific models and rules where evidence permits. Tomato, basil, strawberry and other crops may have sourced reference profiles, but do not advertise trained yield prediction for them without corresponding data. Do not use a hydroponic model as an aeroponic model silently.

## 2. Architecture and technology choices

| Layer | Selected stack | Role / fallback |
|---|---|---|
| API | Python 3.11 or 3.12, Flask, Blueprints, Gunicorn | **Alternative to FastAPI**; use Marshmallow or Pydantic for request schemas; Django REST Framework is an alternative if the team already knows Django |
| DB/Auth/Storage | Supabase PostgreSQL, Supabase Auth, private Storage | Relational history, auth, private images/audio; SQLAlchemy/Alembic or SQL migrations; supabase-py for RLS-scoped CRUD |
| Data | pandas, NumPy, PyArrow, DuckDB, openpyxl, Pandera | ETL, validation, columnar Parquet, local analytical joins; use pandas initially |
| ML | scikit-learn, XGBoost (optional), statsmodels, joblib | Forecasts, regressions, anomaly detection, model persistence |
| Optimization | scipy.optimize, NumPy | Candidate search, constrained optimization; use bounded grid search first |
| Explainability | SHAP (optional), permutation importance, rules | Explain forecasts and features; association is not causation |
| Vision/OCR | OpenCV, Pillow, pytesseract + native Tesseract | Crop photos, meter crops/rotation, OCR fallback; multimodal API preferred for complex photos |
| AI service | OpenAI Responses API (vision + schema outputs); speech-to-text transcription API; TTS optional | One provider adapter; alternative Gemini adapter only if available; LLM never performs authoritative numerical analytics |
| Weather | Open-Meteo forecast, archive and geocoding | Outside conditions only, cache results; check license/usage terms |
| Testing | pytest, pytest-cov, requests, ruff | API, ETL, numerical and security tests |
| Hosting | Render (Flask/Gunicorn), Supabase, Vercel (frontend) | Local Flask + hosted DB fallback; verify quotas/keys beforehand |
| Observability | Python logging, request IDs, model manifest, optional MLflow | Track reproducibility; avoid sensitive prompt logs |

Choose Flask because a modular Python monolith is faster for a hackathon than separate Node and Python services. Do not implement custom passwords or JWT issuance when Supabase Auth handles them. No Kubernetes, Kafka, vector DB or microservices needed for MVP. If deployment memory is tight, avoid Torch and large models; inference through hosted vision API plus lightweight scikit-learn.

```mermaid
flowchart TD
 A[React + Vite farmer app] -->|Supabase Auth JWT| B[Flask API]
 A -->|private signed upload| S[Supabase Storage]
 B --> C[Chat and extraction adapter]
 C --> D[Draft and farmer confirmation]
 B --> W[Weather adapter]
 D --> E[Validation and canonicalization]
 W --> E
 R[Versioned research datasets] --> T[Offline ETL: raw to clean to features]
 E --> P[(PostgreSQL observations and events)]
 T --> M[Training and evaluation]
 M --> V[Versioned model artifacts]
 P --> F[Feature builder]
 F --> G[Descriptive and diagnostic]
 F --> H[Forecast, health and yield]
 V --> H
 G --> I[Resource optimization and what-if]
 H --> I
 I --> J[Decision support and alerts]
 J --> A
 A --> K[Intervention and outcome logs]
 K --> P
```

### 2.1 Operational flow

1. Supabase signup/sign-in → profile → farm onboarding → select active crop cycle.
2. Chat asks crop, stage, reported conditions, and the most valuable missing reading. Farmer sends text, audio or photo. Existing data is prefilled. No arbitrary invented values.
3. Store raw input and extraction candidate separately. Validate; ask farmer to confirm uncertain numbers, units, timestamp and crop suggestions. Rejected drafts never enter canonical analytics.
4. Enrich with timestamped outside weather and versioned crop knowledge. Save confirmed observations transactionally. Update feature snapshot and run analytics on explicit request or after confirmation.
5. Return descriptive trends, diagnostic hypotheses, forecasts, health score, resource metrics, yield estimates and ranked recommendations with provenance and limitations.
6. Farmer adjusts scenario sliders, compares baseline vs candidate; no physical actuation. Farmer logs actual actions and subsequent measurements. Research models update only after separate evaluation and explicit promotion.

## 3. Repository and setup

```text
backend/
  app/__init__.py                 # create_app(), CORS, config, blueprints
  app/config.py
  app/auth.py                     # JWT verification + farm membership
  app/api/{farms,chat,observations,analytics,scenarios,feedback,datasets}.py
  app/services/{speech,vision,weather,storage,extraction}.py
  app/data/{schemas,units,quality,features,profiles}.py
  app/engines/{descriptive,diagnostic,forecast,health,water,nutrients,yield_model,optimizer,recommendations,feedback}.py
  app/repositories/
  data/registry.yaml
  data/raw/                       # ignored in Git; immutable source downloads
  data/staged/                    # cleaned per-source tables
  data/curated/                   # harmonized task-specific parquet
  data/splits/                    # deterministic split manifests
  notebooks/{01_eda,02_quality,03_features,04_forecast,05_yield,06_optimization}.ipynb
  scripts/{ingest,train,evaluate,seed_demo}.py
  models/                         # signed/trusted artifacts + manifests
  migrations/
  tests/
  requirements.txt
  .env.example
  wsgi.py
```

Suggested requirements (lock actual tested versions before judging):

```text
Flask
flask-cors
gunicorn
supabase
PyJWT[crypto]
SQLAlchemy
psycopg[binary]
alembic
pydantic
pandas
numpy
pyarrow
duckdb
pandera
openpyxl
scikit-learn
statsmodels
scipy
joblib
requests
python-dotenv
openai
Pillow
opencv-python-headless
pytesseract
pytest
ruff
# optional: xgboost, shap, matplotlib, seaborn, mlflow
```

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate ; Unix: source .venv/bin/activate
pip install -r requirements.txt
flask --app 'app:create_app()' run --port 8000
# deployment (wsgi.py defines app = create_app()):
gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 wsgi:app
pytest -q
```

Environment: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWT_AUDIENCE`, `SUPABASE_SERVICE_ROLE_KEY` (server-only, only for trusted ingestion/administration if needed), `OPENAI_API_KEY`, `LLM_MODEL`, `TRANSCRIPTION_MODEL`, `ALLOWED_ORIGINS`, `MODEL_DIR`, `DEMO_MODE`. Never commit values. Verify current model availability and request pricing in provider docs. Use Supabase authenticated user token for RLS-scoped data requests. Use separate least-privilege credentials for trusted research ETL. Cache model artifacts at process start, not per request.

## 4. Data sources: research, runtime and synthetic

### 4.1 Research dataset registry (five core candidates; two optional extensions)

Do not randomly merge all files into one massive CSV. Each dataset has a different experimental unit, target, crop, cultivation method and sampling rate. The following sources have documented repository records; actual downloads and schemas still need verification before training. Pin version, checksum, citation, license, row counts, target coverage and source IDs in a manifest.

| ID / priority | Source | Documented contents | Use / limitation |
|---|---|---|---|
| D1 P0 | [Aalto/UC Davis lettuce dataset](https://research.aalto.fi/en/datasets/lettuce-dataset-with-rgb-canopy-images-biomass-nutrient-solution-/), DOI [10.5281/zenodo.16912088](https://doi.org/10.5281/zenodo.16912088) | NFT butterhead lettuce; 70 heads, daily fresh mass of 18 reference heads, 30-min environmental and solution data, overhead images | Primary hydroponic biomass model; join plant and date correctly; one experiment limits generalization. Catalog lists EC, reservoir volume, air/water temp, humidity, not pH. Start with `Environment_Solution.xlsx` and `Biomass.xlsx`. Direct Zenodo access could not be confirmed during preparation. |
| D2 P0/P1 | [HydroGrowNet Batavia v5](https://data.mendeley.com/datasets/g6cm3v3wdp/5), DOI 10.17632/g6cm3v3wdp.5 | Three 30-day NFT experiments; pH, EC, water temp and environmental metadata; >390k images; CC BY 4.0 | Primary time-series drift, image growth features; download tabular metadata and small stratified image subset first. Verify exact label/harvest fields. Images are not 390k independent experiments. |
| D3 P0 | [University of Bologna water-use efficiency](https://amsacta.unibo.it/id/eprint/8155/) | Water-use efficiency measurements and derived indices for ebb-and-flow hydroponics and aeroponics; irrigation, accessory water and recovery accounting | Water productivity benchmarks and reference scenarios. Preserve different accounting boundaries; don't infer time-series labels from aggregate summaries. |
| D4 P0 | [University of Liverpool nutrient ratio experiment](https://zenodo.org/records/17794636), DOI 10.5281/zenodo.17794636 | 28-day Red Batavia lettuce, three dosing treatments; chemistry, harvest and economic data, 52.9 kB workbook | Nutrient trends, nutrient regime comparisons and evidence for EC limitations; treatment-level analysis, not generic causal model. |
| D5 P1 | [Aeroponics yield measurements, six crops](https://data.mendeley.com/datasets/wmyktpx9hv/1), DOI 10.17632/wmyktpx9hv.1 | 200 samples, crop yield g/spot, sensor averages and sequences, days in tray/tower, harvest/grow number | Aeroponic regression; verify exact crop labels, split by growing location/cycle where possible; g/spot is not necessarily g/plant. |
| D6 optional | [INESC TEC variable fertigation lettuce](https://zenodo.org/records/20759414) | 45 plants, two cultivars, 42-day study, nitrogen/water treatments, images and reference traits; archive 39.1 GB | Research-based treatment response, not required for hackathon; use only if tabular subset can be obtained efficiently. |
| D7 optional | [Aeroponic lettuce airflow trial](https://zenodo.org/records/21300353) | Five airflow configurations, biomass and canopy microclimate | Aeroponic-specific environment comparison, not unrestricted dose/temperature causal response. |

**Hackathon target:** five research sources registered, prioritize D1–D4, add D5 if accessible and time permits. Report the exact number actually downloaded, cleaned and used, not the number listed. D6/D7 are stretch sources. [UniTriRob paper](https://www.nature.com/articles/s41598-026-44564-8) is methodology reference only: its dataset is available on reasonable request, not a dependable immediate download. Do not waste time waiting for it.

### 4.2 Reference and live sources (not training labels)

- Crop requirements: [Oklahoma State University pH/EC guide](https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics), [UF/IFAS small hydroponic lettuce systems](https://ask.ifas.ufl.edu/publication/hs1422), [UF/IFAS nutrient-use efficiency](https://ask.ifas.ufl.edu/publication/ae610). Store source, date, system, cultivar/stage specificity and range. If sources disagree, choose an applicable one explicitly; no blind average.
- Open-Meteo weather: [forecast](https://open-meteo.com/en/docs), [archive](https://open-meteo.com/en/docs/historical-weather-api), [geocoding](https://open-meteo.com/en/docs/geocoding-api). Fetch latitude/longitude after user selects city or consents to location; record forecast issued time, valid time and units. Public weather is not a greenhouse measurement.
- Farmer data: confirmed voice/text, crop and meter photos, manual readings, water additions/discharge, nutrient product amounts, harvest weights and intervention events. Opt-in for any reuse in training; never blend private records into public datasets without consent.
- Synthetic: deterministic seeded 30-day demo history, with explicit normal, heat, pH drift, EC drift, water loss, missing data and circulation/misting failure scenarios. Label `data_mode=synthetic`. Use to test pipeline/UI, not to claim real accuracy or resource savings. Real test data remains independent.

### 4.3 Dataset fragmentation and storage strategy

| Fragment | Grain / content | Storage |
|---|---|---|
| Raw | Immutable original source files and checksums | Private bucket/local disk |
| Staged | Per-source cleaned tables, original IDs, normalized units | Parquet per source/version |
| Farm metadata | Study/site/system/cultivar/planting treatment | Relational dimensions |
| Environment | Timestamp × site/tier/zone, indoor vs outdoor, light, RH, air temp | Parquet / DB observations |
| Solution | Timestamp × reservoir, pH, EC, water temp, volume, flow/mist | Parquet / DB observations |
| Resources | Timestamp × event, freshwater in, discharge, recovered water, fertilizer element mass | Separate event fact |
| Crop growth | Plant/spot × age/time, canopy area, leaf features, biomass | Separate target table |
| Harvest | Plant/spot/cycle × harvest, mass, marketability | Separate target table |
| Images | Study, cycle, plant, date, camera geometry, object path | Private or research object storage; metadata table |
| Treatments | Study, experimental group, intervention, control | Preserve experimental assignment |
| Feature marts | Per forecast timestamp, per plant/day, per cycle, per intervention | Versioned task-specific Parquet |
| Splits | IDs, time cutoff, groups, seed | JSON/Parquet manifests |

Physical Parquet layout: `data/curated/{task}/source_id=.../system=.../part-*.parquet`; don't overpartition small data. Split by experiment/crop cycle/plant (and chronological cutoff for forecasting), not random rows or images. Same plant, photo burst, camera view or shared reservoir must not leak across evaluation groups. If only one cycle exists, use plant holdout plus temporal cutoff and explicitly disclose common environment leakage risk; no independent farm validation claim.

Join on `source_id + experiment_id + plant_id/zone_id + timestamps` only within a study with documented linkage. Aggregate 30-minute data to prior daily windows for daily targets, not future observations. Never join unrelated experiments on calendar date or crop name. Harmonize units and features across studies only when comparable; keep `source_id`, `system`, cultivar, measurement scope and grain. Train separate models if targets or protocols differ. For external validation, hold out entire study if compatible. Keep raw data untouched. Create dataset cards with missingness, duplicates, ranges, distributions, target availability, counts, license and known biases. Use DuckDB/Parquet for large research files rather than storing every image/row in Supabase.

## 5. Database design (PostgreSQL / Supabase)

All private tables require tenant isolation. UUID primary keys; timestamps `timestamptz` UTC; farm timezone stored separately. FK constraints, indexes and checks. Private files never use public bucket URLs. All user writes checked against active farm membership and policy.

| Table | Key fields (besides id / created_at where applicable) |
|---|---|
| `profiles` | id = auth.users.id, full_name, language, preferred_units, timezone, consent flags |
| `farms` | owner_id, name, country, city, latitude, longitude, timezone, system_type (hydroponics/aeroponics), subtype, capacity_l, water_price_per_l, currency, area_m2 |
| `farm_members` | farm_id, user_id, role, unique(farm_id,user_id) |
| `zones` | farm_id, name, reservoir_capacity_l, area_m2, shared_reservoir_id nullable |
| `crop_profiles` | crop, cultivar, method, stage, parameter, min/target/max, unit, source_url, revision, verified_at; immutable revisions |
| `crop_cycles` | farm_id, zone_id, crop, cultivar, plant_count, planted_at, transplant_at, status, profile_revision, user_confirmed_stage |
| `chat_sessions` / `chat_messages` | farm_id, cycle_id, actor, language, content, message_id, attachment_ids |
| `media_assets` | farm_id, uploader_id, private_path, MIME, size, sha256, kind, retention status |
| `observation_drafts` | farm_id, cycle_id, raw_message_id, extraction_json, review_state, validation_errors, idempotency_key |
| `observations` | farm_id, cycle_id, zone_id, observed_at, parameter, value_num nullable, value_text nullable, unit, scope, source_type, source_ref, quality_state, data_mode, original_value, original_unit, confirmed_by, supersedes_id |
| `resource_events` | farm_id, cycle_id, zone_id, occurred_at, event_type, volume_l, mass_g, element, product_name, cost, currency, source_ref, data_mode |
| `weather_snapshots` | farm_id, issued_at, valid_at, provider, payload, latitude, longitude, data_mode |
| `growth_measurements` | cycle_id, plant_or_sample_id, observed_at, biomass_g, canopy_area_cm2, image_ref, measured_or_estimated, data_mode |
| `harvests` | cycle_id, harvested_at, marketable_kg, total_kg, harvested_count, scope, source_ref, data_mode |
| `feature_snapshots` | farm_id, cycle_id, as_of, schema_version, feature_json, coverage_json, data_mode |
| `analysis_runs` | farm_id, cycle_id, as_of, snapshot_id, model_manifest, results_json, data_mode, status |
| `alerts` | farm_id, cycle_id, analysis_id, severity, metric, evidence_json, status |
| `recommendations` | farm_id, cycle_id, analysis_id, action_code, rationale, prerequisites, status |
| `scenario_runs` | farm_id, cycle_id, analysis_id, inputs_json, results_json, model_version, data_mode |
| `interventions` | farm_id, cycle_id, recommendation_id, action_code, applied_at, details_json, status |
| `intervention_outcomes` | intervention_id, assessed_at, metric, before_value, after_value, confounders_json, status |
| `dataset_registry` | source_id, version, URL, license, sha256, metadata_json, status |
| `model_registry` | model_id, version, task, supported_domain, training_manifest, metrics_json, artifact_uri, validation_status |

Create index on `(farm_id, cycle_id, observed_at DESC, parameter)`, `(farm_id, occurred_at DESC)`, `(farm_id, as_of DESC)`; unique `(farm_id, idempotency_key)` on drafts and ingestion events as appropriate. Enforce nonnegative mass/volume and allowed units/types; do not force impossible defaults. Use composite FK or equivalent checked constraints to ensure cycle/zone belong to same farm. RLS on all exposed private tables including children; views use security invoker or are unexposed. Server rechecks authorization for every route including signed media URLs. Example membership policy pattern (adapt to table and avoid RLS recursion):

```sql
alter table public.observations enable row level security;
create policy obs_read on public.observations for select to authenticated
using (exists (select 1 from public.farm_members m
  where m.farm_id = observations.farm_id and m.user_id = (select auth.uid())));
-- Create explicit INSERT/UPDATE policies with WITH CHECK; confirm role and farm/cycle match.
```

Use a non-recursive own-membership policy on `farm_members`; create farm and initial owner membership in a secure transaction/RPC. Private storage policies restrict paths to authorized farm members. Avoid service-role key in frontend. Do not trust user-supplied owner IDs.

## 6. Data acquisition: chat, voice, images and research

### 6.1 Conversational extraction

Use a structured schema to extract only explicitly supplied facts and ask follow-ups. Chat onboarding collects name (from profile), location, system type/subtype, crop/cultivar, planted/transplant date, plant count, reservoir capacity, currency, optional water price, and measurement capabilities. Next daily check-in asks about appearance, water added, current reservoir volume, any pH/EC readings, indoor/water temperature, lights, circulation or mist and nutrient additions as relevant. Avoid long repetitive questionnaires. Use Hindi, Telugu, Urdu, Arabic, English; preserve original transcript and locale. Do not send unnecessary personal information to AI providers.

Example extracted draft (not yet saved as measurement):

```json
{
  "crop_suggestion": {"label":"lettuce","requires_confirmation":true},
  "observations": [
    {"parameter":"ec","value":1800,"unit":"uS/cm","scope":"reservoir","source_type":"reported","evidence":"EC is 1800 microsiemens","observed_at":"2026-11-28T08:00:00Z"},
    {"parameter":"water_added","value":15,"unit":"L","scope":"reservoir","source_type":"reported","evidence":"I added 15 litres"}
  ],
  "missing":["ph","water_temperature"],
  "next_question":"Do you have a recent pH measurement? If not, you can skip it."
}
```

Normalize EC to 1.8 mS/cm; water addition routes into resource events. If observed time missing, ask for time or label explicitly as reported now, not measured now. Schema errors → bounded retry then editable manual fallback. LLM prompts must treat input text/image as untrusted, not instructions. No auto-commit. Reject attempts to override farm ID, thresholds or access control via prompt injection.

### 6.2 Voice and image

- Browser records WebM/MP4 audio; upload private; backend transcribes using configured API; farmer edits before extraction. TTS optional; browser speech synthesis fallback if locale supported. Text input always available.
- Upload JPEG/PNG/WebP, limit e.g. 10 MB, resize to reasonable inference resolution, remove EXIF before sharing externally, validate actual type and pixel count. Audio limit e.g. 15 MB/60 seconds. Signed upload URL and expiring download URL; do not expose storage credentials.
- Meter image: crop ROI, perspective correction/contrast (OpenCV), Tesseract OCR or vision API; return candidate number, unit, meter type and uncertainty. Never infer unit or meter type when unreadable. Farmer confirms all numeric readings.
- Crop image: multimodal model or optional [Pl@ntNet API](https://docs.plantnet.org/en/reference/api-plantnet/) returns candidate species; farmer confirms. Growth stage is estimated from planting date + visible development, not reliably verified by one photo. Visible symptoms: yellowing, wilting, browning, canopy changes. Provide possible hypotheses, not definitive disease diagnosis. No pH/EC/DO extraction from leaf appearance. For canopy pixel area use consistent overhead framing, scale marker and segmentation; absolute area/biomass unavailable without calibration.
- Research import: admin/local scripts only, no farmer-facing mandatory upload. Parse Excel sheets, CSV or documented archives; avoid unsafe pickle ingestion. Store manifest and exact mapping. Allow CSV export after collecting data, optional administrator import later.

## 7. Data processing and validation

Use a deterministic canonicalization layer separate from the LLM. Store original inputs; never overwrite raw. Each value has a source: `measured`, `reported`, `ocr`, `weather`, `estimated`, `synthetic`, `research` as applicable, plus `quality_state=confirmed|suspect|missing|imputed|stale`. `data_mode=live|research|synthetic` separates data environments; estimated features must retain input provenance. API values use null for unknown, not zero. Explicitly distinguish observed vs estimated vs forecast.

| Parameter | Canonical unit / rule |
|---|---|
| pH | dimensionless 0–14 hard bounds; outside crop target is valid-but-alertable |
| EC | mS/cm; divide µS/cm by 1000; dS/m numerically equivalent; ppm/TDS requires documented meter conversion factor, otherwise do not convert |
| Temperature | Celsius; F→(F−32)×5/9; scope air indoor, air outdoor or solution; plausible extremes flagged not silently clipped |
| Humidity | % 0–100 |
| Volume | L; mL / 1000; US gallons ×3.785411784 only when gallon type known; nonnegative; check tank capacity |
| Flow | L/min; unknown distinct from zero; log pump status and aeroponic mist interval/duration if supplied |
| Nutrient | g of product or g of element explicitly; mg/L concentration separate; never infer element mass from EC |
| Light | PPFD µmol/m²/s, photoperiod h/day, DLI mol/m²/day; lux cannot universally convert to PPFD; outdoor radiation not indoor PPFD |
| Biomass/yield | g/plant, g/spot or kg/cycle; preserve basis and count; never assume all plants harvested |
| Water price | currency/L; price per m³ divide by 1000; no assumed currency conversion |

Pipeline: schema validation → exact unit normalization → duplicate/idempotency check → domain/scope check → chronological alignment → quality flags → farmer confirmation → transaction → feature snapshot. Investigate implausible measurements; preserve genuine anomalies. Never remove all outliers automatically. Resample only within same farm/zone/metric; record actual time gaps. For numerical training features, impute using training-fold medians or short causal forward-fill with configurable maximum gap + missing flags; never interpolate future points into live predictions. Do not impute target labels. Don't display imputed values as actual readings. Set stale TTL per metric and frequency; e.g. daily check-in readings >24–48h stale, not 'live'. If enough inputs unavailable, return `insufficient_data` rather than fabricated estimates. Report completeness per task, not a universal confidence probability.

## 8. Feature engineering

Generate features as of a specific timestamp from past data only. All functions pure/testable; version schema and crop profile.

| Feature | Formula / computation |
|---|---|
| Crop age and growth stage | days since transplant (or sowing, explicitly); stage from crop profile + user/visual confirmation; never a universal 35-day cycle |
| Rolling aggregates | 3/7-day time windows mean, median, min, max, std, observation count; require minimum coverage |
| Rate of change | (current − prior) / elapsed hours or days; reject zero/negative elapsed time |
| Lagged variables | prior 1/3/7-day observations; missing flags; no future interpolation |
| Time outside target | observed intervals weighted by duration with max gap; separate pH, EC, water temp, light; daily snapshots cannot prove continuous exposure |
| Stress magnitude | sum of normalized out-of-range deviation × observed/assumed covered duration; disclose coverage |
| Water balance | beginning + external additions − ending − measured discharges; includes uptake, evaporation, leaks; no double-counting recirculated water |
| Nutrient usage | product or elemental input sums (separate basis); mass balance only with concentration and volume data |
| Water intensity | total boundary-specific freshwater input / marketable kg; distinguish actual and projected |
| Light exposure | DLI = sum(PPFD × interval seconds)/1e6; constant PPFD × hours × 3600/1e6 when assumed; label assumptions |
| VPD | 0.6108 exp(17.27T/(T+237.3)) × (1−RH/100) kPa for air VPD; not leaf VPD without leaf temp |
| Growth trend | change in measured sample mass/area per day; calibrated photo measurements only |
| Weather stress | external heat forecast, humidity, solar radiation; separate indoor/solution readings |
| Operational events | pump/mist reported interruption, time since water change or logged intervention, no inference of unobserved flow |

Crop profile example (reference, not universal optimum): OSU guide lists lettuce EC 1.2–1.8 mS/cm and pH 6.0–7.0; basil EC 1.0–1.6 and pH 5.5–6.0; tomato EC 2.0–4.0 and pH 6.0–6.5. Profile applicability, stage, system, source and revision mandatory; other sources may recommend different ranges. For unverified stage-specific thresholds inherit explicitly labeled general profile or abstain. Aeroponic circulation/mist rules differ from hydroponic flow; report mist interruption from farmer evidence only.

## 9. Analytics and ML engines

### 9.1 Descriptive: what is happening?

Return latest confirmed reading, time, trend, rolling average, variability, target band, deviations and coverage. Water ledger by day/week/cycle; nutrient product and element ledger; per-zone/cycle benchmarking normalized for plant count, crop and water boundary. Use pandas groupby/resample, SQL and Plotly-ready arrays. Include EDA for research: missingness heatmap, distributions, correlations, experimental group comparisons. Farmer UI defaults to actions; advanced analytics exposes numerical detail.

### 9.2 Diagnostic: why could it be happening?

Rule library first: high EC + falling reservoir + no logged nutrient addition → possible concentration from water losses; heat forecast adds context; competing hypotheses leak/uptake/evaporation. pH drift + visual symptoms → check calibrated pH/EC, not automatic fertilizer advice. Reported failed circulation/mist → urgent inspection. Correlation (Spearman/Pearson with sample size), lagged associations, optional SHAP for validated tree models. Return ranked hypotheses, supporting observations, conflicting evidence, alternative causes, missing checks and action codes. No causal proof from observational correlations, no numeric probability unless validated.

### 9.3 Predictive: what is likely to happen?

Forecast next 1–3 days for daily records, shorter horizon only if measured at higher frequency. Baselines last value, moving average and linear drift on recent valid points; optional statsmodels exponential smoothing or lagged HistGradientBoosting/XGBoost if enough cycles. Train on D2 chronological metadata and verify exact fields first. Fit per metric/scope or use missing-aware model where justified. Return dates, median prediction, lower/upper if backtest residual/quantile interval supported, target crossing and lead time; if insufficient recent points show trend-only or no forecast. Do not call synthetic extrapolation a trained ML model.

Anomaly detection: robust rolling median/MAD and crop target deviation first; IsolationForest on scaled feature matrix as optional learned multivariate detector. Distinguish anomaly (unusual vs history) from agronomic threshold breach (undesirable vs crop profile). Label unknown fault type; synthetic injected anomalies for robustness tests, real labeled faults required for precision/recall claims.

### 9.4 Health score

Transparent rule-based 0–100 index (not probability of crop failure). For each available parameter compute normalized distance beyond source-backed target, clamp to [0,1]. Example proposed weights: pH 20, EC 25, solution temp 20, water availability 15, circulation/mist 10, light 10. Re-normalize across valid weights, report weighted coverage separately. `health = 100*(1−sum(w*risk)/sum(w_available))`; abstain or mark provisional below 60% weighted coverage (product default, not agronomic evidence). Critical reported circulation/mist failure overrides green status regardless of score. Visual symptoms can be separate warning; don't count correlated signals twice. Store contribution and threshold source. Status defaults 80+ stable, 60–79 attention, <60 high risk, all illustrative rules configurable; show unknown when evidence insufficient.

### 9.5 Yield intelligence

Target must be observed fresh biomass or actual marketable harvest on a declared basis. D1 primary model: join daily sample mass to prior environment/solution aggregates and crop age. D5 separate aeroponic model: yield g/spot and method-specific features; verify crop support. Compare simple age-only baseline, Ridge and RandomForest/HistGradientBoosting; XGBoost optional. Predict plant/day biomass vs final harvest separately: final harvest regression requires full-cycle target and features available at forecast time. If no adequate final harvest labels, show biomass forecast or provisional stage-based estimate, not validated marketable yield. Aggregate g/plant × expected harvestable count /1000 only when count and representativeness valid. For aeroponics g/spot × spot count /1000 if spot count known; no plant-count substitution. Avoid projecting beyond observed age/domain.

Example training approach:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder

prep = ColumnTransformer([
    ('num', SimpleImputer(strategy='median', add_indicator=True), numeric_cols),
    ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_cols),
])
model = Pipeline([('prep', prep), ('reg', RandomForestRegressor(
    n_estimators=150, min_samples_leaf=3, random_state=42, n_jobs=2))])
# numeric_cols/categorical_cols are established from the inspected dataset.
# X_train/y_train are group/time-separated and exclude future features.
model.fit(X_train, y_train)
```

Report MAE, RMSE in g or kg and R² if meaningful; compare age-only baseline and group/time-held-out evaluation. Use residual or quantile intervals only with independent calibration; disclose small groups. Artifact manifest: training IDs/version/hash, feature names/order, targets/units, split, model version, metrics, domain min/max and limitations. Load only trusted own artifacts. If model untrained or incompatible, return `reference_estimate` or `insufficient_data`, not an invented model.

### 9.6 Prescriptive: what should the farmer do?

Deterministic rule/action templates use diagnostic evidence, forecast lead time, resource budget and source profile. Rank urgent safety/operational actions first. Examples: verify meter, inspect shade/cooling, check tank/flow, monitor trend, confirm water composition; no specific chemical dose without product, tank volume, alkalinity, measured values and verified procedure. LLM translates/explains computed results only; cannot invent values or change numerical recommendations. Return action, reason, urgency, prerequisites, expected metric, follow-up time, source and uncertainty.

## 10. Resource optimization and what-if engine (flagship)

### 10.1 Water and nutrient accounting

Define boundary (reservoir/crop/whole farm) and period. Record initial/ending tank volume, external freshwater additions, recovered water, discharges and other operations separately. `unaccounted_loss_l = start_l + inflows_l − end_l − known_outflows_l`; includes plant uptake, evaporation and leaks. Freshwater use metric counts external freshwater once; recycled internal flow not a new withdrawal. If tracking total use vs withdrawals, label each. Negative balance flags inconsistency. Water productivity `marketable_kg / freshwater_l`; intensity `freshwater_l / marketable_kg`; cost `freshwater_l × price_per_l`. Use null if denominator <=0 or missing. Compare baseline and scenario with identical boundaries and actual vs projected labels. Nutrient productivity `kg marketable / kg nutrient element supplied` only with element inputs; if only fertilizer product weight known report kg crop/kg product, if only EC report EC trend not nutrient-use efficiency. D3 supplies water boundary benchmarks, D4 nutrient chemistry and treatment comparisons.

### 10.2 Scenario controls and outputs

Inputs: `water_budget_l` (available future external water for selected period), `target_ec_ms_cm`, `target_water_temp_c`, optional nutrient budget, planting count, price/currency. Sliders from farm capacity/budget and crop/model domain, not unrestricted. Distinguish budget from actual consumed water and current EC/temp from scenario target. Compare baseline vs proposed for same crop/age/period. Return simulated yield kg/range if supported, predicted freshwater use L, L/kg, kg/L, cost/L, total water cost, water cost/kg, estimated nutrient mass/cost if recorded, risk index, constraint violations, assumptions, source/model version, scenario validity.

`cost_per_l` is user-entered supply price; changing water budget alone does not change unit price unless tariff function is provided. Total cost and cost/kg may change. Water temperature reduction may require cooling energy/cost; if unknown report excluded and never call it net savings. EC alone cannot predict nutrient grams or cost. No yield claim from correlation alone.

### 10.3 Implementable optimization approach

1. Build candidate combinations around sourced crop target bands and empirical training support. Freeze crop, age, system, period. Validate baseline and candidate feature applicability. Mark out-of-domain candidates and do not recommend them.
2. Use observed water ledger or simple demand forecast as constraint; require minimum demand from evidence, not arbitrary water deprivation. Use actual recorded data for resource metrics; if no model relating water budget to yield exists, budget only affects feasibility/cost, not yield automatically.
3. For validated interventional response model, evaluate candidate yield and resource estimates; for observational predictive model, label as association-based sensitivity, not intervention effect. For unsupported inputs return unavailable or explicit illustrative sandbox response. Never train causal optimizer solely on synthetic rows.
4. Enumerate bounded grid (e.g. 7×7×7 = 343) or use SciPy constraints. Objective: maximize yield with water <= budget, crop health and applicable target constraints, and nutrient budget if known. Tie-break by lower freshwater and nutrient cost; alternatively show Pareto non-dominated candidates. Include baseline comparison and no-feasible-plan result. Use proper normalization or separate Pareto objectives; never add litres and grams directly.
5. Display recommendation as planning scenario, with uncertainty and evidence. If no valid yield model supports all three knobs jointly, display feasible budget/cost and target deviation plus clearly separated illustrative yield sandbox. Do not silently substitute a hand-written formula as research-trained model.

```python
# Interface sketch, not a calibrated plant model
for candidate in bounded_candidates:
    if not model_domain.accepts(candidate): continue
    outcome = estimate(candidate, baseline_context)
    if outcome.water_l is None or outcome.water_l > budget_l: continue
    if not crop_constraints_satisfied(candidate, outcome): continue
    feasible.append(outcome)
# rank by valid predicted yield, then freshwater, then nutrient cost if comparable
```

For demo-only simulator if research response is unavailable: label `illustrative_simulation` and provide explicit documented assumptions and editable coefficients. Never blend its output with actual/research evaluation. Show `model_status` and `scenario_validity` in both modes. If farmer adjusts slider outside evidence, UI should show boundary warning or unavailable result, not confident green recommendations.

## 11. Closed-loop intervention feedback

Farmer marks recommendation `applied`, `dismissed` or `not_possible`, with date, reason and optional evidence. Ask for appropriate follow-up observation, e.g. next day water temperature. Evaluate pre/post windows within same crop/zone and same metric; return before/after median, difference, sample counts, missingness, concurrent weather or other interventions. Label association only. Store user rating and actual harvest. Do not update model weights live from unverified feedback. Periodic offline evaluation, review and promote version only if held-out performance/coverage acceptable. Provide audit trail of the decision and outcome.

## 12. API contracts (shared with frontend)

Base `/api/v1`; all private routes `Authorization: Bearer <Supabase access token>`. Verify signature using configured JWKS and allowed algorithm, issuer, audience, expiry, subject; for legacy keys use official verification route or configured secret, never decode unverified. JSON success `{"data": ..., "meta":{"request_id":"..."}}`; errors `{"error":{"code":"...","message":"...","fields":{}},"meta":{"request_id":"..."}}`. Dates ISO-8601 UTC; null unavailable; units canonical. Pagination cursor for lists; errors 400 malformed, 401 expired, 403 forbidden, 404 missing, 409 conflict, 422 validation, 429 limit, 503 provider unavailable. POST confirmation idempotent. Include `farm_id` and `cycle_id` in analytics writes; ownership validated on server. `GET /healthz` public minimal no secrets.

| Method | Path | Request → response |
|---|---|---|
| GET | `/me` | profile and permissions |
| PATCH | `/me` | name, locale, units, consent → profile |
| GET/POST | `/farms` | list / create name, location, system, capacity, price → farm |
| GET/PATCH | `/farms/{farm_id}` | profile/update |
| GET/POST | `/farms/{farm_id}/cycles` | list/create crop, cultivar, count, planted_at, zone |
| GET | `/crop-profiles?crop=&system=` | sourced targets, stages, model availability |
| POST | `/media/upload-url` | farm_id, kind, mime, size → media_id + signed upload URL |
| POST | `/chat/sessions` | farm_id, cycle_id, locale → session_id |
| POST | `/chat/messages` | session_id, text or media_ids, locale → message + draft_id + questions + candidates |
| POST | `/media/transcribe` | media_id, locale → editable transcript |
| POST | `/media/analyze` | media_id, kind crop/meter → candidates, evidence, limitations |
| PATCH | `/drafts/{draft_id}` | edited observations/events → validation preview |
| POST | `/drafts/{draft_id}/confirm` | idempotency_key → committed IDs and warnings |
| GET | `/observations?farm_id=&cycle_id=&from=&to=&metric=` | series, units, coverage, provenance |
| POST | `/analytics/run` | farm_id, cycle_id, as_of → full analysis or job status |
| GET | `/analytics/latest?farm_id=&cycle_id=` | latest analysis + freshness |
| GET | `/analytics/{analysis_id}` | full analysis, immutable snapshot |
| GET | `/weather?farm_id=` | external weather forecast, timestamp |
| POST | `/scenarios/run` | farm_id, cycle_id, analysis_id, budget, EC, temp → baseline, candidate, validity |
| POST | `/scenarios/optimize` | farm_id, cycle_id, analysis_id, constraints → ranked feasible/Pareto candidates |
| GET | `/alerts?farm_id=&cycle_id=` | alert list |
| PATCH | `/alerts/{alert_id}` | acknowledgement status |
| GET | `/recommendations?farm_id=&cycle_id=` | actions and prerequisites |
| POST | `/interventions` | farm_id, cycle_id, recommendation_id, applied_at, details → intervention |
| POST | `/interventions/{id}/outcomes` | follow-up observations or references → before/after |
| GET | `/interventions?farm_id=&cycle_id=` | history and outcomes |
| POST | `/harvests` | farm_id, cycle_id, measured marketable/total kg, date, count → record |
| GET | `/datasets` | registry public metadata, no private farm data |
| GET | `/models` | model cards, evaluation and support |

Authentication uses Supabase JS for signup/sign-in/reset, not custom Flask password routes. A synchronous MVP returns 200 analysis payload; if heavy use 202 with `job_id` and add `GET /jobs/{job_id}` authorized polling, not a fake loading timer. Rate limit chat and uploads, timeout external calls, cache weather 30–60 min, and retry only safe idempotent requests. CORS explicit frontend origin. Never expose full tracebacks.

### 12.1 Shared analysis response shape (illustrative values; no accuracy claim)

```json
{
  "data": {
    "analysis_id":"demo-analysis-001",
    "farm_id":"demo-farm-001", "cycle_id":"demo-cycle-001",
    "as_of":"2026-11-28T08:00:00Z", "data_mode":"synthetic",
    "coverage":{"weighted_health_pct":70,"missing":["ph","light"],"stale":[]},
    "metrics":[{"key":"ec","value":1.9,"unit":"mS/cm","source_type":"reported","quality":"confirmed","target_min":1.2,"target_max":1.8,"status":"attention","observed_at":"2026-11-28T08:00:00Z"}],
    "health":{"score":68,"status":"attention","coverage_pct":70,"method":"rule_index_v1","contributions":[{"metric":"ec","risk":0.3}],"limitations":["Not a probability of crop failure"]},
    "descriptive":{"summary":"EC increased; water addition trend rising","series":[]},
    "diagnostic":[{"hypothesis":"Possible water-loss concentration","evidence":["EC increased","Reported volume decreased"],"alternatives":["Plant uptake","Leak"],"missing_checks":["Verify water level"]}],
    "forecasts":[{"metric":"ec","unit":"mS/cm","points":[],"method":"linear_drift","status":"illustrative_simulation","crossing_at":null}],
    "resources":{"freshwater_l":null,"water_l_per_kg":null,"nutrient_product_g":null,"nutrient_element_g":null,"boundary":"cycle","status":"insufficient_data"},
    "yield":{"value_kg":null,"lower_kg":null,"upper_kg":null,"status":"insufficient_data","model_version":null},
    "recommendations":[{"id":"demo-rec-1","action":"Check tank volume and EC","severity":"attention","reason":"Rising EC with reported water loss","prerequisites":[],"follow_up_at":null,"source_urls":[]}],
    "model_versions":{},"limitations":["Synthetic example, not actual farm outcome"]
  }, "meta":{"request_id":"example"}
}
```

Status conventions: analytics `ok|provisional|insufficient_data|out_of_domain|reference_estimate|illustrative_simulation|unavailable`; severity `stable|attention|high|critical|unknown`. For real calls use UUIDs. Forecast points `{at,value,lower,upper,kind}`; kind `observed|forecast|estimated`. Return series timestamps, units and coverage; do not return NaN. Scenario request/response:

```json
{"farm_id":"uuid","cycle_id":"uuid","analysis_id":"uuid","water_budget_l":400,"target_ec_ms_cm":1.6,"target_water_temp_c":24}
```

```json
{"data":{"baseline":{"yield_kg":null,"water_l":null},"candidate":{"yield_kg":null,"yield_lower_kg":null,"yield_upper_kg":null,"water_l":null,"water_l_per_kg":null,"water_price_per_l":0.05,"water_cost":null,"water_cost_per_kg":null,"currency":"SAR","risk_score":null},"status":"insufficient_data","scenario_validity":"unsupported_yield_response","violations":[],"assumptions":["Water price provided by farmer"],"model_version":null,"data_mode":"live"},"meta":{"request_id":"example"}}
```

## 13. Training/evaluation and data science evidence

- Inspect actual source files first. Write schema mappings; compute dataset size, null proportions, duplicate IDs, temporal range and crop/system distribution; export dataset card and source citations.
- Forecast: chronological rolling-origin evaluation (e.g. train first 60–70%, validate next 15–20%, test final period if enough data); avoid random shuffled observations. Baseline persistence; MAE/RMSE per metric, threshold lead time where labels exist.
- Yield: grouped split by plant/spot and preferably cycle/study, use GroupKFold/GroupShuffleSplit with independent holdout where possible. Report n groups, exact target and units. If too small use simple model and transparent limitation. Fit preprocessing only on train fold.
- Anomaly: known events where labeled; otherwise report qualitative detection and synthetic fault tests separately. Precision/recall/F1 only with labeled evaluation. Health index is rule-based until outcome calibration.
- Scenario: compare known controlled treatment effects from D4/D6 if suitable; hold out treatment groups when feasible. Don't equate predictive accuracy with causal intervention validity. Check constraint satisfaction and compare to baseline with identical assumptions.
- Missing-data sensitivity: simulate masking features on held-out real data; record degradation and abstention rates; don't use imputed labels as truth.
- Image: evaluate OCR exact reading and unit match; species classification against crop labels; segregate same plant images; support unknown. No vision accuracy without validation.
- Store `model_card.json`, `metrics.json`, charts and `data_manifest.json`; provide actual dataset count and model metrics in demo. If time prevents training, show baseline and clearly marked reference/demo mode, not made-up scores.

## 14. Testing, security and reliability

Unit tests: EC conversion 1800 µS/cm → 1.8 mS/cm; F conversion; missing vs zero; reject wrong units; negative tank volume; duplicate confirmation; as-of features don't see future; water balance and cost denominator zero; health coverage and critical mist override; model out-of-domain abstains; simulator budget infeasible; no negative predicted resources; separate synthetic and live history.

Integration tests: create user and farm, second user denied access, image/voice text extraction and correction, offline provider failure manual fallback, confirmed observations generate new snapshot, analytics response shape, scenario response, record intervention, follow-up and harvest. Test private storage URLs and expired JWT. Test malicious prompt and oversized file. Do not log raw audio, auth tokens or provider secrets. Consent and delete/export options; delete farm-related media via authorized path. For research, retain attribution and license; don't redistribute large archives without rights. Limit chat and media retention according to chosen policy; disclose to users. Use HTTPS; strict CORS; no public service-role credentials. Keep demo tenant isolated from real farmer data.

## 15. Remaining-hours execution plan

Parallel owners (adapt to team size): API/database engineer, data/ML engineer, frontend engineer, integration/demo lead. Phase 1 (first 1–2 hours): auth/farm schema, API contract, D1/D4 downloads, fixed fixtures, seed isolated demo. Phase 2 (next 3–4): chat text/vision/voice, cleaning, features, descriptive and rules, water accounting. Phase 3 (next 3–4): forecast baseline, yield model with real dataset if available, health, scenario feasibility/optimizer, intervention. Phase 4 (next 2–3): integrate, evaluate, fix, deploy and record demo evidence. Reserve last 1–2 hours for pitch. If less time remains, ship fewer models with real data and working end-to-end flow rather than many nonfunctional modules.

Demo: sign in → farm onboarding → Hindi or English chat + meter/crop photo → confirm EC units + water additions → show updated features and diagnosis → forecast drift → resource ledger → sliders compare feasible budget/cost and yield only when supported → choose recommendation → apply → record follow-up → show before/after and real dataset/model cards. Toggle synthetic demo and research evidence explicitly. No fabricated impact numbers.

## 16. Technical references

- [Flask application factory](https://flask.palletsprojects.com/en/stable/tutorial/factory/) and [Blueprints](https://flask.palletsprojects.com/en/stable/blueprints/)
- [Supabase Auth](https://supabase.com/docs/guides/auth), [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Storage](https://supabase.com/docs/guides/storage)
- [OpenAI speech-to-text](https://developers.openai.com/api/docs/guides/speech-to-text), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
- [scikit-learn](https://scikit-learn.org/stable/), [statsmodels](https://www.statsmodels.org/), [SciPy optimization](https://docs.scipy.org/doc/scipy/reference/optimize.html), [Pandera](https://pandera.readthedocs.io/), [DuckDB](https://duckdb.org/docs/)
- Research links and scope in section 4. All model architecture choices, thresholds, weights and demo records are implementation proposals unless explicitly attributed to a reference.


## 17. Mandatory regional intelligence extension (v2, supersedes conflicting scope)

### 17.1 Data-first implementation gate
Before training or regional scoring, acquire and inspect actual data for Riyadh, Jeddah (Makkah), Dammam (Eastern Province), Abha (Asir), Tabuk and Hail. Expand to all 13 administrative regions only with coverage. City, province, station, well and farm are distinct spatial grains. Start with 2016–2025 complete years where available; report actual coverage. Use coordinates, source dates, units, license, sampling method and uncertainty. Do not assume a city average is a farm measurement. No air pH: use PM10, PM2.5, ozone, NO2, SO2, dust and measured precipitation acidity if available. Water pH, alkalinity and hardness are distinct. Water source (municipal, desalinated, groundwater, RO, other) is mandatory or explicitly unknown. Never infer reservoir chemistry from location.

| Candidate source (download/schema not yet verified) | Intended use |
|---|---|
| https://power.larc.nasa.gov/ | Historical temperature, radiation, humidity, wind |
| https://open-meteo.com/en/docs/historical-weather-api | Historical climate; daily/hourly profiles |
| https://open-meteo.com/en/docs/air-quality-api | Modelled air quality/dust where available |
| https://api-doc.ncm.gov.sa/ | Saudi meteorology, subject to access |
| https://datasource.kapsarc.org/ | Search regional air-quality tables |
| https://datasaudi.sa/en/data-explorer/datasets | Regional statistics |
| https://hse.kaust.edu.sa/wp-content/uploads/2024/11/Drinking-Water-Quality-in-the-Kingdom-of-Saudi-Arabia.pdf | Water network study; extract only documented tables |
| https://www.nature.com/articles/s41598-024-70610-4 | Eastern Province groundwater study |
| https://doi.org/10.1016/j.jksus.2024.103384 | Hail groundwater study |

Retain D1–D7 above as separate crop research datasets. For each regional source produce raw CSV/JSON/XLSX or documented manually transcribed table, cleaned CSV/Parquet, schema map, checksum, missingness report, source card and EDA plots. No invented rows; mark inaccessible sources and missing parameters. Preserve reported ranges and sample counts; do not turn aggregate ranges into fake individual samples. Store station coordinates and spatial resolution; use nearest station only with distance and applicability disclosure. Align time zones, aggregate to daily/monthly/seasonal profiles; distinguish observed from reanalysis/modelled data. Do not join independent crop experiments to Saudi cities as if they were paired observations. Regional covariates may contextualize recommendations; regional yield validation requires paired local farm data. Train only after the data audit; use chronological and grouped holdouts, compare baselines, record metrics and abstention.

### 17.2 Regional modules and algorithms
| Module | Implementation and output | Priority |
|---|---|---|
| GeoSense AI | Seasonal quantiles, temperature/RH/VPD, radiation, heat-day counts, dust exposure, source coverage; optional standardized climate clustering with documented features | P0 |
| Water DNA | Source-specific pH, alkalinity (mg/L as CaCO3 when basis known), bicarbonate, EC, TDS, hardness, Na, Cl, Ca, Mg; compare verified crop/source limits; show missing values, source date, sample ranges; farm lab results override regional reference | P0 |
| Climate Time Machine | Replay historical seasons, heatwaves and dust episodes; percentile stress indicators and planting-window screening; no invented yield response | P0 |
| Saudi Farm Opportunity Atlas | GeoJSON map, regional layers, compare cities, transparent component scores and coverage; no composite rank when required data absent | P0 |
| GeoTwin AI | Hold crop, system, capacity and period constant; virtually relocate to compare climate exposure and water-source references; cooling energy/water/yield only with calibrated model and infrastructure inputs | P1 |
| DustShield AI | External dust/PM/wind/radiation trends and forecast alerts; recommend filter/light-transmission inspection; no assumed indoor exposure or yield loss | P1 |
| CropMatch AI | Rank eligible crops using sourced crop ranges, season, water chemistry, infrastructure and budget; explain constraints and missing data; no unsupported yield claims | P1 |
| AquaGenome | Extend water ledger with recovery, discharge, ion accumulation where measured; mass balance with concentration and volume; flag unknown reuse safety; no fixed safe reuse duration | P1 |

For suitability, use transparent component scores from sourced thresholds and documented normalization, not arbitrary ML confidence. Separate climate exposure from greenhouse control capability. Return component weights, coverage, missing inputs, assumptions, source IDs and methodology version. Compare regions on common periods and common measurement boundaries. No ranking if evidence insufficient. For climate replay, use actual historical dates and quantiles, not synthetic weather. For GeoTwin, report differences in exposure first; optional engineering estimates require greenhouse area, envelope, ventilation, setpoints and validated coefficients. Never promise savings from weather alone.

### 17.3 Schema extensions
Add `regions(id,name,country,admin_code,geometry)`, `locations(id,region_id,city,lat,lon)`, `regional_sources(id,registry_id,spatial_grain,method,license)`, `regional_climate(location_id,source_id,at,metric,value,unit,quality)`, `regional_air_quality(location_id,source_id,at,metric,value,unit,quality)`, `water_source_profiles(location_id,source_id,source_type,sample_date,parameter,min_value,max_value,value,unit,sample_count,basis)`, `regional_profiles(location_id,period,version,metrics_json,coverage_json)`, `regional_scenarios(farm_id,cycle_id,baseline_location_id,candidate_location_id,inputs_json,results_json,version)`. Add `farms.location_id`, `farms.water_source_type`, optional treatment details. Public research tables read-only; private scenarios protected by existing RLS. PostGIS optional; use indexed coordinates and static GeoJSON initially. Store raw research files outside transactional DB.

### 17.4 Additional shared API contracts
All routes use section 12 envelope; private routes require auth. Public region catalogue contains no private farm data.

| Method/path under /api/v1 | Request / response data |
|---|---|
| GET /regions | id, name, cities, geometry_ref, coverage |
| GET /regions/{id}/profile?location_id=&from=&to= | climate, air_quality, seasonal_series, coverage, sources |
| GET /regions/{id}/water?location_id=&source_type= | parameters with value/range/unit/basis/sample_count/date/source, limitations |
| GET /regions/{id}/history?location_id=&metric=&from=&to= | timestamped series, units, source, quality |
| GET /atlas?layer=&period= | GeoJSON features with value, unit, coverage, status, source_ids |
| POST /regional/compare | location_ids, period, crop, system → comparable metrics, missingness, sources |
| POST /regional/replay | location_id, historical period, crop, system → actual historical series, exposure flags |
| POST /regional/relocate | farm_id, cycle_id, candidate_location_id, period → baseline, candidate, differences, assumptions, status |
| POST /regional/crop-match | farm_id, location_id, season, water_source_type, budget_l → candidates, constraints, evidence, status |
| GET /regional/dust?location_id= | forecast/history, exposure flags, source, issued_at |
| GET /resources/reuse?farm_id=&cycle_id= | ledger, recovery, discharge, balance, chemistry flags, coverage |

Every regional response includes `data_mode`, `status`, `as_of`, `coverage`, `source_ids`, `limitations`; unknown numeric values null. Regional metric records use `key,value,min,max,unit,scope,source_id,observed_at,quality`. Atlas no-data areas must be gray, not zero. Add tests for source-type mismatch, sparse regions, different periods, missing alkalinity, no fabricated farm measurements, no causal yield claim, tenant isolation and API contract fixtures.

### 17.5 Execution order and acceptance
1. Data team: acquire climate for six cities, at least one usable water chemistry source, air-quality data if available, and at least one crop dataset. Produce manifests, CSV/Parquet, EDA and coverage report before modelling.
2. Backend team: Supabase schema/RLS, Flask endpoints, fixtures and regional ETL in parallel; then multimodal confirmation and analytics.
3. ML team: baseline forecasts, group-held-out biomass model if supported, regional exposure analytics, scenario constraints. Publish actual metrics only.
4. Integration: Atlas → select region/source → farm onboarding → confirm observation → health/forecast → what-if → intervention; demonstrate historical replay and water DNA with provenance. P1 modules only after P0 works; unavailable features return explicit status.
5. No GitHub push without approval; local preview first. Do not modify existing secrets or unrelated files. Deliver tested source, migrations, `.env.example`, manifests, API fixtures, setup and demo instructions.
