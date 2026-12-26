# Setup Guide

Zero-to-running instructions for **GridPilot v2** on Windows (PowerShell).

## Prerequisites

| Tool | Version | Check |
|---|---|---|
| Python | 3.13 (`py -3.13`) | `py -3.13 --version` |
| Node.js | 20+ | `node --version` |
| npm | 10+ | `npm --version` |
| Gemini API key | *Optional* (offline templates work out of the box) | `GEMINI_API_KEY` |

## 1. Python Engine Setup

```powershell
cd D:\PROJECTS\GridPilot-v2\services\engine
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[api,dev]"
```

> `pydantic==2.14.4` is pinned in `pyproject.toml`. To enable the optional Gemini SDK extra as well:
> ```powershell
> .\.venv\Scripts\python.exe -m pip install -e ".[api,dev,llm]"
> ```

Run the Pytest suite (42 checks):
```powershell
.\.venv\Scripts\pytest.exe -v
```

Start the FastAPI engine:
```powershell
.\.venv\Scripts\uvicorn.exe gridpilot_engine.api:app --reload --host 127.0.0.1 --port 8000
```

## 2. Next.js Web Setup

In a **second PowerShell terminal**:
```powershell
cd D:\PROJECTS\GridPilot-v2
Copy-Item .env.example .env.local
npm install
npm run db:seed
npm run check:setup
npm run dev
```

Open `http://localhost:3000`.

## 3. Running Side-by-Side with Original GridPilot

To compare `GridPilot-v2` against `GridPilot` simultaneously, run v2 on port `3001`:
```powershell
$env:PORT = "3001"
npx next dev -p 3001
```

## 4. Environment Variables (`.env.local`)

| Variable | Default | Description |
|---|---|---|
| `ENGINE_API_URL` | `http://127.0.0.1:8000` | Server-side FastAPI target for Next.js `/api/*` BFF routes. |
| `GRIDPILOT_DB_PATH` | `data/gridpilot.db` | Optional override for SQLite database path (read by Python engine). |
| `GEMINI_API_KEY` | *(blank)* | Optional. Enables `GEMINI_GROUNDED` multilingual briefs; falls back to `OFFLINE_TEMPLATE` when unset. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Optional Gemini model override. |

## 5. Cloud Demo Deployment (Vercel + Render)

GridPilot v2 supports a **$0 split cloud deployment**:

- **FastAPI Engine → Render Free** (via [render.yaml](../render.yaml), region `singapore`, Python `3.13.6`, `pydantic==2.14.4`).
  - `GRIDPILOT_DB_PATH=/tmp/gridpilot.db` (ephemeral SQLite WAL storage — resets on Render Free sleep or redeploy; visitors can click **Load 7-Day Demo** to re-seed instantly).
  - `GEMINI_API_KEY` is intentionally left blank (`sync: false`) so the public demo runs verified offline templates with zero quota risk.
- **Next.js 15.5.31 Web + BFF → Vercel Hobby** (`.vercelignore` excludes `services/`, `tests/`, `data/`, `docs/`, and `.github/`).
  - Set `ENGINE_API_URL` in Vercel Project Settings to your Render service URL (e.g. `https://gridpilot-engine.onrender.com`). Trailing slashes are trimmed automatically.
  - All BFF routes export `maxDuration = 60` with `55s` upstream `fetch` timeouts so cold-starting Render requests finish gracefully.

## 6. Useful Commands

| Command | Purpose |
|---|---|
| `npm run dev` | Start Next.js dev server (`http://localhost:3000`) |
| `npm run build` | Production build check |
| `npm run typecheck` | TypeScript strict check (`tsc --noEmit`) |
| `npm run lint` | ESLint 9 check |
| `npm test` | Vitest unit tests (`src/**/*.test.ts`) |
| `npm run db:seed` | Load 7-day synthetic demo via `POST /api/v1/demo/load` |
| `npm run check:setup` | Verify Node, engine health, WAL mode, fixtures, PII hygiene, AI flag |

## Troubleshooting

- **`Engine unreachable` in `check:setup`:** Confirm `uvicorn` is running on `127.0.0.1:8000` and matches `ENGINE_API_URL` in `.env.local`.
- **Advisory shows `OFFLINE_TEMPLATE`:** Expected when `GEMINI_API_KEY` is blank or `force_offline` is toggled. Numeric firewall verification still runs identically.
- **Port already in use:** Pass `-p 3001` to `next dev` or `--port 8001` to `uvicorn` and update `ENGINE_API_URL`.
