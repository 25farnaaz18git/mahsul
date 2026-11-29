# maḥṣūl (محصول) — More Harvest. Less Water.

**DATANYX 2026 — AgroTech | PS1801: Smarter Hydroponics and Aeroponics for Water-Scarce Regions**

## Project Structure

```text
Datanyx2026/
├── Backend/                  # Python Flask + PostgreSQL/PostGIS + Firebase Admin + Gemini + ElevenLabs + ML
├── frontend/                 # React + Vite + TypeScript + Tailwind CSS + Firebase Web SDK
├── start-mahsul.ps1          # One-click Windows startup script (PostgreSQL check + Flask + Vite)
├── stop-mahsul.ps1           # Safe shutdown script (stops only app processes started by start-mahsul.ps1)
├── INTEGRATION_REPORT.md     # Full-stack integration, verification, and recovery report
├── README.md                 # This file
└── mahsul-frontend.zip       # Untouched original frontend archive (recovery backup)
```

## Local Startup (Windows PowerShell)

1. Ensure **PostgreSQL** is running and `mahsul_db` is accessible via `Backend/.env`.
2. Ensure `Backend/.venv` and `frontend/node_modules` are present.
3. Run the one-click startup script from the workspace root:

```powershell
.\start-mahsul.ps1
```

4. Open the application:
   - **Frontend:** http://localhost:5173
   - **Backend API:** http://127.0.0.1:8000 (health check: http://127.0.0.1:8000/ready)

5. To stop only the application processes started by `start-mahsul.ps1` (without touching PostgreSQL):

```powershell
.\stop-mahsul.ps1
```

## Manual Startup (Alternative)

### Backend
```powershell
cd Backend
.\.venv\Scripts\python.exe run.py
```

### Frontend
```powershell
cd frontend
npm run dev -- --host localhost --port 5173
```
