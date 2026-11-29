# MAḤṢŪL — Frontend Integration Reference
> **For GPT Astra / Frontend Team.** Last updated: 2026-11-29
> Base URL: `http://127.0.0.1:8000` (local dev) · All endpoints are under `/api/v1/`
> CORS: `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000` (`supports_credentials: true`)

---

## 1. Authentication

Every protected endpoint requires a Firebase ID Token in the `Authorization` header.

```
Authorization: Bearer <firebase_id_token>
```

Obtain the token via `firebase.auth().currentUser.getIdToken()`.

Tokens expire after 1 hour. Refresh before expiry. On `401`, redirect to login.

---

## 2. AgriCopilot Chat

### Create Session
```
POST /api/v1/chat/sessions
Authorization: Bearer <token>
Content-Type: application/json

{ "farm_id": "<uuid>", "language": "ar" }
```

**Response**
```json
{
  "session_id": "<uuid>",
  "farm_id": "<uuid>",
  "language": "ar",
  "created_at": "2026-11-28T10:00:00Z"
}
```

---

### Send Message
```
POST /api/v1/chat/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "session_id": "<uuid>",
  "message": "What pH should my lettuce reservoir be at?",
  "language": "ar",
  "voice_mode": false
}
```

**Response — Structured Dict (new format)**
```json
{
  "message": "For hydroponic lettuce, target a reservoir pH of 5.8 to 6.2. At Riyadh's high ambient temperatures, check pH twice daily as heat accelerates drift.",
  "summary": "Target reservoir pH 5.8–6.2 for hydroponic lettuce",
  "recommended_actions": [
    "Check pH twice daily during Riyadh summer",
    "Flush reservoir if EC exceeds 2.5 mS/cm"
  ],
  "sources": [
    { "title": "Hydroponic Guidelines", "type": "research" },
    { "title": "Saudi Historical Climate (Riyadh)", "type": "database" }
  ],
  "limitations": [],
  "language": "ar",
  "speech_text": "For hydroponic lettuce, target a reservoir pH of 5.8 to 6.2. At Riyadh's high ambient temperatures, check pH twice daily as heat accelerates drift.",
  "response_mode": "gemini",
  "draft_id": null,
  "extraction": null,
  "requires_confirmation": false,
  "voice_synthesis": null
}
```

**`response_mode` values and what to show the user:**

| `response_mode`     | Meaning                                             | UI indicator                        |
|---------------------|-----------------------------------------------------|-------------------------------------|
| `"gemini"`          | Full Gemini AI response with RAG grounding          | AI orb pulse · no badge needed      |
| `"local_fallback"`  | Gemini unavailable; deterministic local reply       | Show "Limited AI" subtle badge      |
| `"extraction"`      | Observation extraction draft awaiting confirmation  | Show confirmation card              |

> [!IMPORTANT]
> `message` **never contains raw Markdown** (`#`, `**`, backticks, HTML tables).
> Render it as plain text. Do NOT pass it through a Markdown renderer.

**`voice_synthesis` block** (when `voice_mode: true`):
```json
"voice_synthesis": {
  "status": "available",
  "endpoint": "/api/v1/voice/synthesize",
  "text": "<speech_text>",
  "language": "ar",
  "voice_id": "pCKbQ4EPGE06zpEPGNvS"
}
```

> [!WARNING]
> **ElevenLabs TTS is currently blocked (HTTP 402 — Voice Library voices require paid plan).**
> The `voice_synthesis` block is returned but actual audio synthesis will fail until the ElevenLabs subscription is upgraded.
> Always have a text-only fallback ready.

---

### Confirm Observation Draft
```
POST /api/v1/chat/confirm-draft
Authorization: Bearer <token>
Content-Type: application/json

{ "draft_id": "<uuid>", "farm_id": "<uuid>" }
```

---

## 3. Voice — Speech-to-Text (Transcription)

```
POST /api/v1/media/transcribe
Authorization: Bearer <token>
Content-Type: multipart/form-data

audio: <file>          (WebM, WAV, MP3, OGG, M4A — max ~10 MB, ≤ 60 s)
language: "ar"         (optional — omit for auto-detection: "ar" | "hi" | "en" | "auto")
```

**Response**
```json
{
  "transcribed_text": "الحموضة عندي ست فاصلة ثلاثة اليوم",
  "language_requested": "ar",
  "language_detected": "ar",
  "status": "transcribed",
  "confidence": null,
  "provider": "elevenlabs",
  "note": "Confidence is not natively reported by ElevenLabs Scribe v2."
}
```

> [!WARNING]
> **ElevenLabs STT is currently blocked (HTTP 401 — API key missing `speech_to_text` permission).**
> The `/transcribe` endpoint exists and validates requests, but Scribe v2 calls will fail until the ElevenLabs API key scope is updated in the ElevenLabs dashboard (Speech tab → API Keys → enable speech_to_text).
> Fall back gracefully to text input.

**Error responses:**
```json
{ "error": { "code": "unsupported_file_type",        "message": "..." } }
{ "error": { "code": "file_too_large",               "message": "..." } }
{ "error": { "code": "recording_too_short",          "message": "..." } }
{ "error": { "code": "recording_too_long",           "message": "Max 60 seconds" } }
{ "error": { "code": "provider_missing_permissions", "message": "..." } }
```

---

## 4. Voice — Text-to-Speech (Synthesis)

```
POST /api/v1/voice/synthesize
Authorization: Bearer <token>
Content-Type: application/json

{
  "text": "درجة الحموضة في خزانك مناسبة اليوم.",
  "language": "ar",
  "voice_id": "pCKbQ4EPGE06zpEPGNvS"
}
```

**Success response:** `Content-Type: audio/mpeg` binary MP3 stream

**Headers:**
```
X-Voice-Id: pCKbQ4EPGE06zpEPGNvS
X-Voice-Language: ar
X-Voice-Model: eleven_flash_v2_5
```

Play with:
```js
const blob = new Blob([response.data], { type: 'audio/mpeg' });
const url = URL.createObjectURL(blob);
const audio = new Audio(url);
audio.play();
```

**Voice IDs:**

| Language | Voice ID                   | Notes                            |
|----------|----------------------------|----------------------------------|
| Arabic   | `pCKbQ4EPGE06zpEPGNvS`     | Selected from ElevenLabs voices  |
| Hindi    | `P1bg08DkjqiVEzOn76yG`     | Selected from ElevenLabs voices  |
| English  | `eVbXsk380mCSd98VvvmQ`     | Selected from ElevenLabs voices  |

---

## 5. Voice — Status & Mascot Scripts

### Voice Status
```
GET /api/v1/voice/status
Authorization: Bearer <token>
```

Returns provider health, configured voices, and feature flags. Never exposes the API key.

---

### Mascot Scripts (Animated Farmer Narration)
```
GET /api/v1/voice/mascot/scripts?language=ar
Authorization: Bearer <token>
```

Returns 14 narration scripts for the animated AI orb / farmer mascot.

**Script IDs and trigger points:**

| Script ID           | When to show                                      |
|---------------------|---------------------------------------------------|
| `welcome`           | First app open / onboarding step 1                |
| `farm_setup`        | After farm profile created                        |
| `first_observation` | After first measurement logged                    |
| `analytics_complete`| After `/analytics/run` returns                    |
| `alert_detected`    | When `health.status` ≠ `"optimal"`               |
| `yield_predicted`   | When YieldSense returns a prediction              |
| `water_saved`       | When WUE benchmark is met                         |
| `geosense`          | When viewing regional climate data                |
| `growthsense`       | When viewing growth stage recommendations         |
| `cropguard`         | When CropGuard health score shown                 |
| `yieldsense`        | When YieldSense panel opens                       |
| `aquaoptimizer`     | When AquaOptimizer water balance shown            |
| `farmlab`           | When FarmLab scenario comparison runs             |
| `agri_copilot`      | When AgriCopilot chat first opens                 |
| `language_selection`| On language picker interaction                    |

> [!NOTE]
> Mascot narration is **user-triggered, never auto-advancing**. Play the script audio on user tap/click of the mascot orb. Do not auto-play on route change.

**Script object:**
```json
{
  "id": "welcome",
  "language": "ar",
  "text": "مرحباً بك في محصول...",
  "speech_text": "مرحباً بك في محصول...",
  "category": "onboarding"
}
```

---

## 6. Analytics Engine

### Run Full Analytics
```
POST /api/v1/analytics/run
Authorization: Bearer <token>
Content-Type: application/json

{
  "farm_id": "<uuid>",
  "cycle_id": "<uuid>",
  "as_of": "2026-11-28T12:00:00Z"
}
```

**Response keys used by frontend:**

```json
{
  "farm_id": "...",
  "as_of": "...",
  "coverage": {
    "has_ph": true, "has_ec": true, "has_water_temp": false,
    "has_air_temp": false, "has_humidity": false, "observation_count": 4
  },
  "health": {
    "score": 72,
    "status": "moderate",
    "alerts": ["EC is elevated at 2.8 mS/cm. Target range is 1.2–2.0 mS/cm."],
    "recommendations": [
      { "priority": 1, "action_text": "Dilute reservoir EC to 1.8 mS/cm by adding fresh water." }
    ]
  },
  "metrics": [ { "parameter": "ph", "value": 6.1, "unit": null, "z_score": -0.3, "flag": "normal" } ],
  "descriptive": { "observation_count": 4, "time_span_days": 2, "mean_ph": 6.1, "mean_ec_ms": 2.8 },
  "diagnostic": [ { "type": "alert", "code": "ec_high", "severity": "warning", "message": "..." } ],
  "water_balance": {
    "freshwater_in_l": 50.0, "water_recovered_l": 10.0,
    "net_consumption_l": 40.0, "water_l_per_kg": 22.0,
    "wue_vs_benchmark_pct": 37.0
  },
  "yield": {
    "status": "predicted",
    "biomass_value": 85.0,
    "biomass_unit": "g",
    "model": "ridge_alpha10",
    "r2": 0.6178,
    "note": "Validated for hydroponic Red Batavia lettuce only."
  },
  "regional": { "city": "Riyadh", "mean_temp_max_c": 36.4, "mean_rh_pct": 25.1 }
}
```

> [!IMPORTANT]
> `health.status` values: `"optimal"` · `"good"` · `"moderate"` · `"poor"` · `"critical"` · `"no_data"`
> `yield.status` values: `"predicted"` · `"insufficient_data"` · `"out_of_domain"`
> Never display a yield number when `status ≠ "predicted"`.

---

## 7. Observations (Farm Measurements)

### Log Observation
```
POST /api/v1/observations
Authorization: Bearer <token>
Content-Type: application/json

{
  "farm_id": "<uuid>",
  "parameter": "ph",
  "value_num": 6.1,
  "unit": null,
  "scope": "reservoir",
  "source_type": "manual",
  "observed_at": "2026-11-28T10:30:00Z"
}
```

**Valid `parameter` values:** `ph` · `ec` · `water_temp` · `air_temp` · `humidity` · `plant_height` · `biomass`

**Valid `source_type` values:** `manual` · `sensor` · `reported` · `imported`

After a successful observation POST, the AgriCopilot cache for this farm is automatically invalidated — the next chat message will reflect the new data.

---

### Get Observations
```
GET /api/v1/observations?farm_id=<uuid>&limit=20&offset=0
Authorization: Bearer <token>
```

---

## 8. Regional Intelligence (GeoSense AI)

### Get Region Overview
```
GET /api/v1/regions/<region_id>
```

### Get Air Quality
```
GET /api/v1/regions/<region_id>/air-quality
```

> [!NOTE]
> Air quality data is **live** — `regional_air_quality` contains **83,729 metric rows** (13,968 hourly timestamps × 6 metrics across 6 Saudi cities). The endpoint returns up to 1,000 rows per request. Sample response includes `at`, `metric`, `unit`, `value` fields.
>
> The `/api/v1/regions` endpoint returns `{"data": [{id, name, ...}, ...]}` as a **flat array** (not `{data: {regions: [...]}}`). Index into `data` directly.
>
> Atlas layer `air` returns a GeoJSON-style feature collection with `features[n].properties` containing `city`, `layer`, `location_id`, `region`, `status`, `unit`, `value`.

### Atlas Layers
```
GET /api/v1/atlas/layers?layer=climate&period=2025
```

### Climate Simulation
```
POST /api/v1/climate/simulate
{ "location_id": "<uuid>", "year": 2024, "month": 7, "crop": "lettuce" }
```

### Regional Comparison
```
POST /api/v1/regions/compare
{ "location_ids": ["<uuid1>", "<uuid2>"], "crop": "lettuce" }
```

---

## 9. FarmLab Scenarios

```
POST /api/v1/scenarios/run
Authorization: Bearer <token>
Content-Type: application/json

{
  "farm_id": "<uuid>",
  "scenario": {
    "ph_target": 6.0,
    "ec_target": 1.8,
    "water_temp_c": 22
  }
}
```

---

## 10. Datasets & Models

```
GET /api/v1/datasets               # 8 registered scientific datasets
GET /api/v1/models                 # 1 ML model (hydroponics_lettuce_biomass Ridge)
```

> [!NOTE]
> **Adaption Labs Synthetic Dataset (`saudi_hydroponics_qa.csv`)**: `1,000` synthetic instruction-response pairs (`372` Arabic, `355` English, `273` Hindi) are imported into `adaption_labs_records` in `mahsul_db` for multilingual AgriCopilot evaluation only. They are **never** surfaced as RAG `sources` or used to train `YieldSense`.

---

## 11. AI Orb / Waveform Synchronization

The animated AI orb should pulse in sync with actual audio playback, **not** with API request timing.

```js
// Recommended pattern
const audio = new Audio(audioObjectURL);

audio.addEventListener('play',  () => orb.setState('speaking'));
audio.addEventListener('pause', () => orb.setState('idle'));
audio.addEventListener('ended', () => orb.setState('idle'));

// Waveform: use Web Audio API AnalyserNode on the same audio source
const ctx = new AudioContext();
const src = ctx.createMediaElementSource(audio);
const analyser = ctx.createAnalyser();
src.connect(analyser);
analyser.connect(ctx.destination);
// Read analyser.getByteTimeDomainData() on each animation frame
```

Do NOT animate the orb based on API response time — only on real audio events.

---

## 12. Language Codes

| Code | Language | Script       | ElevenLabs Voice ID     | Live Verified |
|------|----------|--------------|-------------------------|---------------|
| `ar` | Arabic   | Arabic       | `pCKbQ4EPGE06zpEPGNvS` | ✅ |
| `hi` | Hindi    | Devanagari   | `P1bg08DkjqiVEzOn76yG` | ✅ |
| `en` | English  | Latin        | `eVbXsk380mCSd98VvvmQ` | ✅ |

Pass language as 2-letter ISO 639-1 code. The backend also accepts `ar-SA`, `hi-IN`, `en-US` and strips the region suffix.

---

## 13. Error Response Format

All API errors use this structure:
```json
{
  "error": {
    "code": "snake_case_error_code",
    "message": "Human-readable description"
  },
  "meta": {}
}
```

**Common error codes:**

| HTTP | Code                        | Meaning                                   |
|------|-----------------------------|-------------------------------------------|
| 400  | `validation_error`          | Bad request / missing required field      |
| 400  | `unsupported_file_type`     | Audio upload format not accepted          |
| 400  | `recording_too_long`        | Audio > 60 seconds                        |
| 401  | `unauthorized`              | Missing or invalid Firebase token         |
| 403  | `forbidden`                 | Valid token but no access to this resource|
| 404  | `not_found`                 | Resource does not exist                   |
| 422  | `out_of_domain`             | YieldSense: non-lettuce crop requested    |
| 422  | `insufficient_data`         | YieldSense: morphological data missing    |
| 429  | `rate_limit_exceeded`       | Too many Gemini requests (20/min/user)    |
| 402  | `paid_plan_required`        | ElevenLabs Voice Library needs paid plan  |
| 503  | `provider_unavailable`      | External AI provider temporarily down     |

---

## 14. `.env.example` additions

```
# Gemini Multi-Key (3 keys for failover)
GEMINI_API_KEY=
GEMINI_API_KEY_1=
GEMINI_API_KEY_2=
GEMINI_API_KEY_3=
LLM_MODEL=gemini-3-flash-preview
GEMINI_THINKING_BUDGET=64    # Internal reasoning token budget (0 = disabled)

# ElevenLabs Voice AI
ELEVENLABS_API_KEY=
ELEVENLABS_STT_MODEL=scribe_v2
ELEVENLABS_TTS_MODEL=eleven_flash_v2_5
ELEVENLABS_VOICE_ID_AR=
ELEVENLABS_VOICE_ID_HI=
ELEVENLABS_VOICE_ID_EN=
VOICE_PROVIDER=elevenlabs
VOICE_ENABLED=true
```

> [!CAUTION]
> Never expose `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, or Firebase credentials in frontend code, browser logs, or API responses.

---

## 15. Image Analysis (Crop Vision & Meter Reading)

### Analyze Crop Photo
```
POST /api/v1/media/analyze-crop
Authorization: Bearer <token>
Content-Type: multipart/form-data

image: <file>          (JPEG, PNG, WebP — max 10 MB)
farm_id: <uuid>        (optional — includes farm crop context)
```

**Response:**
```json
{
  "visible_observations": ["Green leafy lettuce growing in NFT channel", "Marginal chlorosis on oldest leaves"],
  "possible_stress_indicators": ["Marginal and tip chlorosis on older foliage"],
  "hypotheses": [
    {
      "observation": "Yellowing on margins of older leaves",
      "possible_causes": ["Mobile nutrient redistribution", "Natural senescence"],
      "confidence": "medium"
    }
  ],
  "growth_stage_estimate": "vegetative",
  "limitations": ["Root system hidden from view"],
  "recommended_measurements": ["pH and EC of nutrient solution"]
}
```

> [!NOTE]
> `visible_observations` is always a non-empty list when a recognizable plant is present. If the image is unrecognizable or insufficient, the list will be empty and `limitations` will explain why.

---

### Analyze Meter Photo (pH / EC / Temperature)
```
POST /api/v1/media/analyze-meter
Authorization: Bearer <token>
Content-Type: multipart/form-data

image: <file>          (JPEG, PNG, WebP — max 10 MB)
```

**Response:**
```json
{
  "readings": [
    { "value": "6.18", "unit": null,     "meter_type": "ph",          "confidence": "high", "readable": true },
    { "value": "1.62", "unit": "mS/cm",  "meter_type": "ec",          "confidence": "high", "readable": true },
    { "value": "21.4", "unit": "°C",     "meter_type": "temperature", "confidence": "high", "readable": true }
  ],
  "image_quality": "good",
  "limitations": []
}
```

> [!IMPORTANT]
> Only use `value` from readings where `readable === true`. When `readable === false`, the reading is unrecognizable and should not be pre-filled in the observation form.
> Live verified with actual pH/EC/temperature meter photograph: pH 6.18, EC 1.62 mS/cm, temp 21.4°C — all `confidence: "high"`.

