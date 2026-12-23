# GridPilot — Deterministic Energy & Tariff Optimizer

A local-first energy billing, smart-meter anomaly detection, Time-of-Day (ToD) load shifting, and rooftop solar + battery ROI engine with radical provenance tracking and a multilingual Unicode numeric firewall.

**Stack:** Next.js 15 App Router · TypeScript · Tailwind CSS v4 · Recharts · Zod · Vitest · FastAPI (Python 3.13) · SQLite WAL · Optional Gemini (`EN` / `HI` / `KN` / `MR`)

> **Transparency Notice:** Sample tariff packs in `data/tariffs/` are flagged `isPlaceholderSample: true` and contain synthetic test rates — never real DISCOM billing rates. Subsidy pack `data/policies/solar_subsidy_sample.json` tracks scheme expiry (`2027-03-31`) and MNRE Dec 21, 2026 OM portal status (`reopening_scheduled_per_mnre_om`).

## Features

- **Progressive slab billing** with fixed charges, FAC, taxes, effective & marginal rates, and line-by-line provenance badges (`VERIFIED`, `COMPUTED`, `ESTIMATE`, `USER_INPUT`)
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
- **[docs/SETUP.md](docs/SETUP.md)**: zero-to-running PowerShell setup, ports, env vars, side-by-side comparison, troubleshooting
- **[docs/DATABASE.md](docs/DATABASE.md)**: SQLite WAL schema, recursive PII blocking rules, backup/reset
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**: system flow diagram, folder map, design patterns, engine/BFF boundary

## Scripts

`npm run dev` · `npm run build` · `npm test` · `npm run typecheck` · `npm run lint` · `npm run db:seed` · `npm run check:setup`

## Verification

- Python engine: `cd services\engine; .\.venv\Scripts\pytest.exe -v` (42 checks across billing, ingestion, anomalies, ToD, solar ROI, EvidencePack, numeric firewall, SQLite storage, and FastAPI contracts)
- Web app: `npm run typecheck`, `npm run lint`, `npm test` (Vitest), and `npm run build`
