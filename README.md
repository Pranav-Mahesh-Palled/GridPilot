# GridPilot — Deterministic Energy & Tariff Optimizer

[![CI](https://github.com/Pranav-Mahesh-Palled/GridPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Pranav-Mahesh-Palled/GridPilot/actions/workflows/ci.yml)

A local-first energy billing, smart-meter anomaly detection, Time-of-Day (ToD) load shifting, and rooftop solar + battery ROI engine with radical provenance tracking and a multilingual Unicode numeric firewall.

**Stack:** Next.js 15.5.31 App Router (14 BFF `/api/*` routes) · TypeScript · Tailwind CSS v4 · Recharts · Zod · Vitest · FastAPI (Python 3.13) · SQLite WAL · Optional Gemini (`EN` / `HI` / `KN` / `MR`)

> **Transparency Notice:** Demo tariff packs in `data/tariffs/sample_*_placeholder.json` are flagged `isPlaceholderSample: true` and contain synthetic test rates. Source-cited Karnataka KERC/HESCOM FY 2026-27 packs (`kerc-hescom-lt1-fy2627`, `kerc-hescom-lt3a-fy2627`) are included alongside them — verify LT-3(a) electricity duty %, variable FPPCA, annual true-up, and P&G surcharge against a physical DISCOM bill. Subsidy pack `data/policies/solar_subsidy_sample.json` tracks scheme expiry (`2027-03-31`) and MNRE Dec 21, 2026 OM portal status (`reopening_scheduled_per_mnre_om`).

## Live Demo

- **Frontend (Vercel):** https://grid-pilot-j49xal9vy-nxt-wave-academy.vercel.app
- **Engine Health (Render Free):** https://gridpilot-engine.onrender.com/api/v1/health

> Render Free spins down after ~15 minutes of inactivity (~30–60s cold-start wake-up) and resets `/tmp/gridpilot.db` on sleep or redeploy. Click **Load 7-Day Demo** in the header to re-seed cleanly.

## Features

- **Progressive & flat billing** with fixed charges, optional FPPCA / true-up overrides, taxes, effective & marginal rates, and line-by-line provenance badges (`VERIFIED`, `COMPUTED`, `ESTIMATE`, `USER_INPUT`)
- **4 tariff packs** (2 synthetic demo placeholders + 2 KERC/HESCOM FY 2026-27 schedules: LT-1 Domestic & LT-3(a) Commercial) with configurable power-factor thresholds (`0.90` default / `0.85` lag KERC) and capped PF penalty estimation
- **IS 15959 smart-meter CSV ingestion** with in-memory PII column stripping and anomaly detection (rupee impact ranges)
- **ToD load shifting optimizer** comparing baseline vs. optimized hourly schedules across deferrable loads
- **Dual rooftop solar + battery ROI** (unsubsidized vs. subsidized, conservative / base / optimistic bands, 25-year generation curve)
- **Cryptographic `EvidencePack` (`pack_hash`)** + multilingual advisory briefs (`EN` / `HI` / `KN` / `MR`) enforced by a Unicode numeric firewall (`OFFLINE_TEMPLATE` by default, optional `GEMINI_GROUNDED`)
- **Exportable HTML & Markdown reports** streamed via Next.js BFF routes
- **Server-driven overview blocks** (`src/lib/blocks.ts` + `src/lib/layouts.ts` + `src/components/blocks.tsx`)

## Quick Start

```powershell
# 1. Start the Python FastAPI engine (http://127.0.0.1:8000)
cd services\engine
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[api,dev]"
.\.venv\Scripts\uvicorn.exe gridpilot_engine.api:app --reload --host 127.0.0.1 --port 8000

# 2. In a second terminal at repo root:
npm install
Copy-Item .env.example .env.local
npm run db:seed
npm run check:setup
npm run dev                      # http://localhost:3000
```

Full guides:
- **[docs/SETUP.md](docs/SETUP.md)**: zero-to-running PowerShell setup, ports, env vars, Vercel + Render deployment, troubleshooting
- **[docs/DATABASE.md](docs/DATABASE.md)**: SQLite WAL schema, recursive PII blocking rules, backup/reset
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**: system flow diagram, folder map, design patterns, engine/BFF boundary

## Scripts

`npm run dev` · `npm run build` · `npm test` · `npm run typecheck` · `npm run lint` · `npm run db:seed` · `npm run check:setup`

## Verification

- **Python engine:** `cd services\engine; .\.venv\Scripts\pytest.exe -v` (**50** checks across billing, KERC/HESCOM schedules, ingestion, anomalies, PF thresholds, ToD, solar ROI, EvidencePack, numeric firewall, SQLite storage, data-dir fallback, and FastAPI contracts)
- **Web app:** `npm run typecheck`, `npm run lint` (0 errors, 0 warnings), `npm test` (**5** Vitest tests), and `npm run build` (Next.js `15.5.31`)
