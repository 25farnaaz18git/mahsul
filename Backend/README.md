# maḥṣūl (محصول) — Backend & Data Science Platform

**Tagline:** More Harvest. Less Water.  
**Hackathon:** DATANYX 2026 — Problem Statement 1801 (Smarter Hydroponics and Aeroponics for Water Scarce Regions)

## Architecture

A modular Flask + PostgreSQL + Firebase Authentication + Data Science / ML backend organized around 7 integrated engines:

1. **GeoSense AI** (`app/engines/geosense.py`) — Regional climate, Water DNA, air quality / DustShield, Climate Time Machine, Saudi Farm Opportunity Atlas (GeoJSON), GeoTwin, and CropMatch.
2. **GrowthSense AI** (`app/engines/growthsense.py`) — Crop-specific and growth-stage-specific growing requirements.
3. **CropGuard AI** (`app/engines/cropguard.py`) — Rule-based farm health index, descriptive trends, diagnostic hypotheses, baseline drift forecasts, and alerts.
4. **YieldSense AI** (`app/engines/yieldsense.py`) — ML biomass and yield estimation with strict domain & crop abstention.
5. **AquaOptimizer** (`app/engines/aquagenome.py`, `app/engines/aquaoptimizer.py`) — Water & nutrient accounting and budget-aware constrained optimization.
6. **FarmLab** (`app/engines/farmlab.py`) — Interactive what-if scenario simulation.
7. **AgriCopilot** (`app/services/ai_service.py`) — Gemini-powered multilingual extraction, meter/crop image analysis, and explanation of computed results.

## Local Setup (Windows)

### 1. PostgreSQL 18 Database Setup (pgAdmin 4)
Run `scripts/setup_postgres.sql` in pgAdmin 4 as `postgres` superuser to create `mahsul_app` and `mahsul_db` on `localhost:5432`.

### 2. Python Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Environment Variables
Copy `.env.example` to `.env` and fill in:
- `DATABASE_URL=postgresql+psycopg://mahsul_app:YOUR_PASSWORD@localhost:5432/mahsul_db`
- `FIREBASE_PROJECT_ID` and `GOOGLE_APPLICATION_CREDENTIALS` (path to Firebase Admin SDK JSON outside this repo)
- `GEMINI_API_KEY`

### 4. Initialize Tables & Seed Reference Data
```powershell
python -c "from app import create_app; from app.database.connection import db; app = create_app(); app.app_context().push(); db.create_all()"
python scripts/seed_reference_data.py
```

### 5. Acquire Real Datasets
```powershell
python scripts/acquire_regional_data.py
python scripts/acquire_research_datasets.py
```

### 6. Run Server & Tests
```powershell
pytest -q
python run.py
# Server runs at http://127.0.0.1:8000
```
