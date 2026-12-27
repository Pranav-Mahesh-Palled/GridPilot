# GridPilot — Deterministic Energy & Tariff Optimizer

[![CI](https://github.com/Pranav-Mahesh-Palled/GridPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Pranav-Mahesh-Palled/GridPilot/actions/workflows/ci.yml)

A local-first energy billing, smart-meter anomaly detection, Time-of-Day (ToD) load shifting, and rooftop solar + battery ROI engine with radical provenance tracking and a multilingual Unicode numeric firewall.

**Stack:** Next.js 15.5.31 App Router (14 BFF `/api/*` routes) · TypeScript · Tailwind CSS v4 · Recharts · Zod · Vitest · FastAPI (Python 3.13) · SQLite WAL · Optional Gemini (`EN` / `HI` / `KN` / `MR`)

> **Transparency Notice:** Demo tariff packs in `data/tariffs/sample_*_placeholder.json` are flagged `isPlaceholderSample: true` and contain synthetic test rates. Source-cited Karnataka KERC/HESCOM FY 2026-27 packs (`kerc-hescom-lt1-fy2627`, `kerc-hescom-lt3a-fy2627`) are included alongside them — verify LT-3(a) electricity duty %, variable FPPCA, annual true-up, and P&G surcharge against a physical DISCOM bill. Subsidy pack `data/policies/solar_subsidy_sample.json` tracks scheme expiry (`2027-03-31`) and MNRE Dec 21, 2026 OM portal status (`reopening_scheduled_per_mnre_om`).

## Live Demo

- **Frontend (Vercel):** https://grid-pilot-zeta.vercel.app
- **Engine Health (Render Free):** https://gridpilot-engine.onrender.com/api/v1/health

> Render Free spins down after ~15 minutes of inactivity (~25–60s cold-start wake-up) and resets `/tmp/gridpilot.db` on sleep or redeploy. Click **Load 7-Day Demo** in the header to re-seed cleanly.

## Demo Video

- **Google Drive (instant browser playback):** https://drive.google.com/file/d/1hUcRh-YCONQXYPVB5iNXyK6hP9OZE1Yk/view?usp=sharing
- **Repository copy (44.21 MiB):** [docs/media/video/GridPilot-ScreenCast.mp4](docs/media/video/GridPilot-ScreenCast.mp4)

## Screenshots

| Overview Dashboard (Verified KERC/HESCOM Chip + Live KPIs) | IS 15959 Meter Profile & PII Stripping |
| --- | --- |
| ![Overview dashboard with verified KERC/HESCOM schedule chip and live demo KPIs](docs/media/screenshots/01-overview-dashboard.png) | ![IS 15959 smart-meter hourly load profile with PII column stripping](docs/media/screenshots/02-meter-hourly-profile.png) |

| ToD Load Shift Optimizer | Dual Rooftop Solar + Battery ROI |
| --- | --- |
| ![Time-of-Day load shift optimizer comparing baseline and optimized 24h schedules](docs/media/screenshots/03-tod-load-optimizer.png) | ![Dual unsubsidized vs subsidized rooftop solar and battery ROI table](docs/media/screenshots/04-solar-battery-roi.png) |

| Multilingual Advisory Brief — Kannada (Firewall PASS) | Multilingual Advisory Brief — English (Firewall PASS) |
| --- | --- |
| ![Kannada advisory brief passing Unicode numeric firewall with 17 numbers checked](docs/media/screenshots/05-advisory-kannada-firewall.png) | ![English advisory brief passing Unicode numeric firewall with 17 numbers checked](docs/media/screenshots/06-advisory-english-firewall.png) |

![EvidencePack SHA-256 integrity view with HTML and Markdown export buttons](docs/media/screenshots/07-evidence-pack-sha256.png)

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
- **Web app:** `npm run typecheck`, `npm run lint` (0 errors, 0 warnings), `npm test` (**11** Vitest tests across **4** files), and `npm run build` (Next.js `15.5.31`)
