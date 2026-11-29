# maḥṣūl (محصول) | Frontend implementation specification

**Version 2.0 · DATANYX · AgroTech problem 1801**  
**Tagline:** More Harvest. Less Water.  
**Companion:** `MAHSUL_BACKEND.md` (authoritative API contracts, data science and security). This is an implementation brief, not a claim of completed software.

## 1. Mission and non-negotiable scope
Build a premium, region-aware, software-only intelligence platform for hydroponic and aeroponic farms in water-scarce regions. Location and water source come before crop recommendations. Support voice, text, crop photos, existing meter photos, confirmed observations, real research datasets, forecasts, optimization and intervention tracking. No compulsory CSV input, custom IoT, ESP32 or automatic physical actuation. Regional climate and water profiles are contextual references, not live farm readings. Air has no conventional pH; display air quality and dust instead. Unknown is not zero. Never present simulated data as measured or research-validated.

## 2. Strict frontend stack
React 18+ with Vite, TypeScript strict mode, Tailwind CSS, React Router DOM, Motion for React (Framer Motion), Lenis, GSAP ScrollTrigger, Lucide React, Recharts, Leaflet/React Leaflet, Zustand, TanStack Query, Axios, React Hook Form + Zod, i18next, SVG and lightweight Canvas. Select compatible React Bits, Aceternity and Magic UI components; customize rather than blindly copy. Use accessible shadcn/ui primitives where useful. No Next.js, no separate Node backend, no Firebase, no Lovable Cloud. Supabase JS is used only for auth and authorized signed media uploads; Flask owns analytics and application API. Backend uses Flask, Supabase PostgreSQL/Auth/private Storage, pandas, scikit-learn, SciPy, optional XGBoost/SHAP, OpenAI vision/transcription and Open-Meteo. Do not implement backend or create an independent database in the frontend generation stage.

## 3. Design references (self-contained; no additional uploads required)
Inspect accessible references independently; if inaccessible, use the requirements below and disclose the limitation. Do not claim inspection without access. Respect asset/component licenses.

- https://autoevolve-one.vercel.app/ — primary reference for cinematic scroll-linked storytelling, masks, pacing and interaction engineering; not automotive branding.
- https://github.com/Morizz00/HFT26-TEAM-42 — candidate implementation reference; verify actual source before reuse.
- https://www.datanyx.in/ — typography, section composition, navigation, footer and transitions.
- https://reactbits.dev/ — Split Text, Scroll Reveal, Scroll Float, Spotlight Card, Count Up, selective fluid effects.
- https://ui.aceternity.com/ — Container Scroll Animation, Tracing Beam, Sticky Scroll Reveal, Hero Parallax.
- https://magicui.design/ — Animated Beam, Number Ticker, Animated List, Border Beam.
- https://21st.dev/ and https://www.awwwards.com/ — selective creative layout inspiration.
- https://motion.dev/, https://lenis.darkroom.engineering/, https://gsap.com/docs/v3/Plugins/ScrollTrigger/ — animation implementation references.
- https://ui.shadcn.com/ — accessible UI primitives.

Use original or licensed imagery of Saudi desert, modern indoor farms, NFT channels, aeroponic root chambers, reservoirs and mist nozzles. No irrelevant soil farming. Prefer lightweight original SVG technical illustrations and optimized WebP/AVIF imagery. No broken placeholder URLs. Document assets and attribution.

## 4. Visual identity and motion direction
Brand wordmark: `maḥṣūl` with optional Arabic `محصول`; use ASCII `mahsul` for paths and identifiers. Deep forest #071A12, botanical #123D2B, emerald #22C55E, aqua #38D9C5, ivory #F5F5EB, sand #D8C3A5, charcoal #101814. Headings Manrope/Space Grotesk, UI Inter, numbers IBM Plex Mono, Arabic Noto Sans Arabic. Verify glyph coverage for ḥ and ṣ. Landing dark cinematic with sand-to-green transition; app primarily light, readable, high contrast. Distinct visual language for research and farmer modes. Status colors always accompanied by text/icons. Use real responsive layouts, not fixed desktop screenshots.

### Mandatory cinematic landing sequence
1. Splash: droplet follows a root path into the wordmark; short, skippable, once per session.
2. Desert hero: layered dunes, atmospheric depth, scroll-linked camera motion, bold typography, launch CTA.
3. Regional intelligence: Saudi map emerges with selectable city markers; demonstrate location-dependent conditions with labeled data.
4. Desert-to-farm transformation: pinned timeline, masks, water paths and layered imagery; not merely two fading images.
5. Hydroponics and aeroponics: interactive SVG cross-sections with moving water, roots, mist, reservoir and clickable component labels; educational simulation, not live telemetry.
6. Multimodal intelligence: voice waveform, photo/meter extraction, editable confirmation, animated data pipeline into analytics.
7. Research and optimization: animated beams from regional and crop datasets to forecasts, scenario comparisons and evidence; illustrative values explicitly labeled.
8. Atlas/GeoTwin reveal: scroll-controlled dashboard perspective, historical replay preview, CTA and oversized editorial footer.

Use GSAP for pinned/masked scroll timelines, Lenis for landing smooth scroll, Motion for component/page transitions. One coordinated scroll loop; clean up listeners and timelines on unmount. No generic fade-in-only landing, repetitive cards, excessive glassmorphism, heavy 3D or scroll hijacking. Dashboard motion should be restrained, fast and functional. Support prefers-reduced-motion, keyboard, touch and ordinary laptops. Lazy-load map/chart routes and expensive assets; aim for smooth 60 FPS where hardware permits. Mobile uses simplified unpinned storytelling if necessary. Never sacrifice forms or navigation for animation.

## 5. Routes and navigation
| Route | Screen | Priority |
|---|---|---|
| / | Cinematic landing | P0 |
| /login, /register | Supabase authentication | P0 |
| /onboarding | Region, water source, farm, crop cycle | P0 |
| /dashboard | Farmer health and action overview | P0 |
| /farms | Farm/zone/cycle management | P0 |
| /assistant | Multimodal assistant, confirmation | P0 |
| /atlas | Saudi Farm Opportunity Atlas | P0 |
| /regions/:id | GeoSense regional profile | P0 |
| /water-dna | Water chemistry intelligence | P0 |
| /climate-history | Climate Time Machine | P0 |
| /analytics | Four types of analytics, trends | P0 |
| /yield | Biomass/harvest prediction | P0 |
| /resources | Water and nutrient ledgers | P0 |
| /simulator | What-if and optimizer | P0 |
| /alerts | Early warnings and recommendations | P0 |
| /interventions | Actions, outcomes and harvest | P0 |
| /research | Dataset registry, EDA, model cards | P0 |
| /geotwin | Virtual relocation | P1 |
| /dustshield | Dust exposure intelligence | P1 |
| /crop-match | Crop suitability | P1 |
| /water-reuse | AquaGenome | P1 |
| /hydrotwin | Educational interactive farm twin | P1 |
| /settings | Profile, locale, consent, export/delete | P0 |

Desktop sidebar groups: Farm, Regional Intelligence, Analytics, Decisions, Research. Mobile bottom nav: Home, Atlas, Assistant, Insights, More. Persistent farm/cycle selector, data mode, last update and locale. Protect private routes; public landing and public research catalogue can remain accessible. Preserve deep links and back navigation.

## 6. Screen requirements and behavior

### 6.1 Region-first onboarding
Select Saudi region and city on map/search, then water source (groundwater, municipal, desalinated, RO-treated, other/unknown), optional treatment, system (NFT/DWC/other hydroponic or aeroponic), crop/cultivar, planting date, count, reservoir capacity, growing area, currency, optional water price and measurement capabilities. Start with Riyadh, Jeddah, Dammam, Abha, Tabuk, Hail; distinguish city from administrative region. Display coverage before recommendations. Ask for missing readings without forcing them. No precise location permission required; manual selection works. Default demo lettuce NFT; do not silently reuse hydroponic models for aeroponics.

### 6.2 Atlas and GeoSense (flagship)
Interactive Leaflet map with city markers, region boundaries from licensed GeoJSON, layer selector (heat, humidity, radiation, dust, water chemistry, crop suitability, coverage), period filter, legend with units and source, region drawer and compare up to three cities. No-data regions gray/hatched, never zero. Show actual source date, station distance/resolution, coverage, observed vs modelled data. Use comparable periods; do not rank when required inputs missing. Regional profile includes seasonal temperature/RH, radiation, heat days, wind, air quality, water source summaries and provenance. Map selection flows into onboarding and scenario comparison. No invented region scores.

### 6.3 Water DNA
Source-specific chemistry cards and range plots: pH, alkalinity, bicarbonate, EC, TDS, hardness, sodium, chloride, calcium, magnesium. Display units/basis, sample count, date, min/max and source. Distinguish regional reference from confirmed farm lab/meter data. Allow manual confirmed lab readings via assistant. Highlight missing parameters and potential buffering/salinity concerns without prescribing unsupported chemical doses. No inferred pH from photos or weather.

### 6.4 Climate Time Machine
Historical year/season selector, playback timeline, actual daily weather chart, calendar heatmap, heatwave/dust event markers and percentile summaries. Pause/scrub, compare years, show missing intervals. Show crop exposure flags only against sourced profiles; outdoor exposure is not greenhouse measurement. No fabricated historical series in live mode.

### 6.5 Multimodal assistant
Chat with text, microphone recording, crop image and meter image upload; show upload progress, preview, cancel, editable transcription and manual fallback. Use signed private upload flow. Candidate extraction cards show parameter, value, unit, timestamp, evidence and missing fields. Farmer edits and explicitly confirms; never auto-save model guesses. Crop image suggests visible symptoms and possible causes, not definitive diagnosis. Meter scan requires numeric and unit confirmation. On success refresh analytics, dashboard and alerts. Support English, Arabic, Hindi, Telugu, Urdu; RTL Arabic/Urdu, text fallback and optional speech output. Handle denied microphone, provider failure and unsupported media.

### 6.6 Dashboard and analytics
Farmer dashboard prioritizes next action, health index with coverage, latest confirmed metrics, crop age, resource summary, external weather and alerts. Each reading has provenance and freshness; no live IoT label. Analytics tabs: descriptive (trends, rolling averages), diagnostic (hypotheses, supporting/conflicting evidence), predictive (observed/forecast chart with supported intervals), prescriptive (ranked actions and constraints). Show health index as rule score, not probability. Unknown, stale, provisional and out-of-domain states must be distinct. Yield screen separates biomass g/plant or g/spot from marketable kg/cycle, shows baseline, model card, held-out MAE/RMSE/R² only if provided, and limitations. Explainability shows actual SHAP/permutation data or rule contributions, never fake feature importance.

### 6.7 Resource intelligence and FarmLab
Water ledger: freshwater additions, recovery, discharge, reservoir balance, unaccounted loss, L/kg, kg/L and cost; nutrient ledger distinguishes product grams, elemental grams and EC. Same boundary and period for comparisons. What-if sliders for water budget, target EC, target solution temperature, optional nutrient budget, plant count and price; bounds from backend profile/capacity. Debounce or explicit Run, cancel stale requests. Baseline vs candidate cards for supported yield, water, cost, efficiency, risk and constraints. Optimizer returns ranked feasible/Pareto candidates, no-feasible-plan and assumptions. Do not calculate yield or savings in frontend. Water budget × price may be shown as maximum budget cost only, not actual consumption. Clearly separate illustrative sandbox from actual analytics.

### 6.8 Additional regional innovations
- GeoTwin: select candidate city, freeze farm configuration, compare historical exposure, water source references and supported engineering estimates; no invented regional yield or cooling savings.
- DustShield: external dust/PM/wind/radiation charts, event alerts, filter and light-transmission inspection recommendations; no inferred indoor exposure.
- CropMatch: location, season, source, budget, infrastructure → candidate crop constraints, evidence and eligibility; unsupported predictions abstain.
- AquaGenome: animated recirculation diagram driven by ledger, recovery/discharge/chemistry flags, unknown reuse safety; no automatic dosing.
- HydroTwin: clickable NFT/aeroponic SVG components, confirmed values and timestamp, animated educational flow labeled illustrative. No physical controls.

### 6.9 Alerts, interventions, research and settings
Alert list with severity, evidence, urgency, acknowledge and action. Recommendations allow applied/dismissed/not possible, notes and date; record follow-up observations and compare before/after with sample counts and confounders. Harvest form records actual marketable/total mass and count. Research workspace shows source registry, download/clean/use status, license, coverage, missingness, distributions, correlations, model cards and evaluation artifacts when supplied; CSV/Excel are internal research inputs, not farmer requirement. No invented metrics. Settings: profile, locale, units, consent, private media, export/delete requests; disable unsupported endpoints explicitly.

## 7. API integration contract
Use `/api/v1` and exact paths/shapes in backend sections 12 and 17.4. Success `{data,meta:{request_id}}`; errors `{error:{code,message,fields},meta:{request_id}}`. Supabase access token in Authorization Bearer header; no service role or provider secret in frontend. ISO UTC dates; display farm timezone. Unknown null, not 0. Implement centralized typed client and TanStack Query keys by farm/cycle/location/period; clear private cache on logout. Abort stale requests, retry safe GETs only, handle 401/403/422/429/503, show accessible errors and manual retry. Confirm POST idempotency key; no duplicate writes. Use polling only if backend exposes job endpoint. No fake WebSocket or real-time sensor feed.

| UI domain | API paths (prefix /api/v1) |
|---|---|
| Auth/profile | Supabase JS; GET/PATCH /me |
| Farm | /farms, /farms/{farm_id}, /farms/{farm_id}/cycles, /crop-profiles |
| Assistant | /media/upload-url, /media/transcribe, /media/analyze, /chat/sessions, /chat/messages, /drafts/{draft_id}, /drafts/{draft_id}/confirm |
| Analytics | /observations, /analytics/run, /analytics/latest, /analytics/{analysis_id}, /weather |
| Scenarios | /scenarios/run, /scenarios/optimize |
| Actions | /alerts, /alerts/{alert_id}, /recommendations, /interventions, /interventions/{id}/outcomes, /harvests |
| Research | /datasets, /models |
| Regional | /regions, /regions/{id}/profile, /regions/{id}/water, /regions/{id}/history, /atlas, /regional/compare, /regional/replay, /regional/relocate, /regional/crop-match, /regional/dust, /resources/reuse |

Types must mirror backend status enums: `ok`, `provisional`, `insufficient_data`, `out_of_domain`, `reference_estimate`, `illustrative_simulation`, `unavailable`; severity `stable`, `attention`, `high`, `critical`, `unknown`; data modes `live`, `research`, `synthetic`. Include source IDs, coverage, limitations, timestamps, units and model version. Do not silently invent API fields. Coordinate additional routes (zone editing, research charts, export/delete) with backend before enabling writes.

## 8. Repository, environment and mocks
Suggested structure:
```
src/app/              # router, providers, layouts
src/features/         # auth, farms, assistant, atlas, regional, analytics, scenarios, research
src/components/       # UI primitives, charts, maps, provenance, states
src/animations/       # landing timelines and reduced motion
src/api/              # client, contracts, services, query keys
src/mocks/            # isolated fixtures and mock adapter
src/i18n/             # en, ar, hi, te, ur
src/assets/           # optimized licensed/original assets
```
`.env.example`: `VITE_API_BASE_URL=http://localhost:8000/api/v1`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `VITE_DEMO_MODE=true`. Never commit real values. Demo mode uses deterministic synthetic fixtures matching backend envelopes; persistent visible DEMO badge. Research fixtures only if actual verified data supplied. Live mode must not fall back silently to synthetic. Mock auth explicitly isolated; no fake successful live login. Provide API_CONTRACT.md with route/field mapping, fixture examples and integration gaps. Use npm scripts dev/build/preview/test; local preview first, no GitHub push or deployment without approval. Preserve existing .env and Git files if integrating into an existing project.

## 9. Acceptance and execution
P0 first: landing, auth/onboarding, Atlas/GeoSense, Water DNA, historical replay, assistant confirmation, dashboard, analytics, resources, simulator, interventions and research provenance. P1 after end-to-end flow works; use explicit unavailable states for unfinished integrations. P2 offline sync only after stable MVP. Do not delay data team for UI polish. Data team must acquire and inspect real regional and crop datasets before modelling; frontend may use labeled fixtures meanwhile.

Test: npm build, TypeScript, route navigation, mobile 360px/tablet/desktop, RTL, keyboard/reduced motion, region selection, missing-data map, upload/confirmation, auth isolation, error states, simulator request and response, no-data yield, demo/live separation, intervention flow. Use Vitest/Testing Library and optional Playwright smoke tests. Verify no console errors, no broken links, no secret leakage, no unsupported claims. Deliver full source, assets, lockfile, README with `npm install` / `npm run dev`, env example, API contract, fixture manifest, test results and known limitations. Do not stop at screenshots or a design proposal. Build working frontend now; do not create backend.

## 10. Judge demo narrative
Select Riyadh and water source → inspect regional evidence and compare another city → replay historical heat exposure → create lettuce NFT cycle → submit voice/text or meter photo → confirm readings → see updated health/diagnosis → run supported forecast and what-if → record action and follow-up → show actual research sources and model evaluation. GeoTwin/DustShield/CropMatch/AquaGenome if implemented. Clearly distinguish observed, research, estimated and synthetic results. Never claim actual water savings or model accuracy without evidence.
