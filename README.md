# GridPilot

Local-first deterministic energy billing, smart-meter anomaly detection, ToD load shifting, and rooftop solar + battery ROI engine with radical provenance tracking.

> **Disclaimer:** Sample tariff packs in `data/tariffs/` are flagged `isPlaceholderSample: true` and are synthetic test fixtures—never real utility billing rates. Subsidy pack `data/policies/solar_subsidy_sample.json` tracks scheme expiry (`2027-03-31`) and portal status (`paused_subject_to_portal_slots`).

## Monorepo Layout
- `services/engine/` — Python 3.13 deterministic core + FastAPI REST layer (local SQLite via stdlib `sqlite3`, zero cloud SDKs)
- `apps/web/` — Next.js App Router + TypeScript + Tailwind CSS + Recharts dashboard
- `data/tariffs/` — Versioned JSON tariff packs
- `data/policies/` — Versioned solar subsidy policy pack
- `data/fixtures/` — Synthetic 7-day 15-min IS 15959-style CSV fixture
- `tests/` — Pytest unit & API contract tests

## Privacy & Data Hygiene
- **In-memory PII stripping:** On FastAPI CSV ingestion (`meter_ingestion.py`), known PII columns (`name`, `consumer_name`, `consumer_no`, `account_id`, `meter_serial`, `address`, `phone`, `email`, etc.) are dropped in memory before parsed rows are returned or written to SQLite.
- **Recursive DB key blocking:** `GridPilotStore` recursively rejects forbidden PII keys (`consumer_name`, `customer_name`, `full_name`, `account_id`, `account_no`, `meter_serial`, `address`, `phone`, `mobile`, `email`) on every persisted JSON payload (while permitting domain labels like `todWindows[].name`).

## Running Locally

### 1. Start the FastAPI Engine (`http://127.0.0.1:8000`)
```powershell
cd services\engine
.\.venv\Scripts\uvicorn.exe gridpilot_engine.api:app --reload --host 127.0.0.1 --port 8000
```
Optional environment variables (engine):
- `GRIDPILOT_DB_PATH` — override default SQLite file (`data/gridpilot.db`).
- `GEMINI_API_KEY` — optional key to enable grounded multilingual Gemini advisory generation (`EN` / `HI` / `KN` / `MR`). When unset (or when the optional `google-genai` extra is not installed), GridPilot uses deterministic offline templates that pass the same numeric firewall (`provenance_mode: "OFFLINE_TEMPLATE"`).
- `GEMINI_MODEL` — optional model override (default: `gemini-2.5-flash`).

To install the optional Gemini SDK extra (keeps `pydantic==2.14.4` pinned):
```powershell
cd services\engine
uv pip install --python .venv\Scripts\python.exe -e ".[api,llm]"
```

### 2. Run the Pytest Suite
```powershell
cd services\engine
.\.venv\Scripts\pytest.exe -v
```

### 3. Start the Next.js Dashboard (`http://localhost:3000`)
```powershell
cd apps\web
npm install
npm run dev
```
Optional environment variable:
- `NEXT_PUBLIC_API_URL` — defaults to `http://127.0.0.1:8000`.

### 4. Production Build Check (Web)
```powershell
cd apps\web
npm run build
```

## First Load
Open `http://localhost:3000` and click **Load 7-Day Demo** to seed the local SQLite database with the synthetic 15-minute IS 15959 meter fixture, placeholder tariff packs, deferrable loads, solar ROI bands, and a verifiable `EvidencePack` (`pack_hash`).
