# Architecture

GridPilot v2 pairs a **Next.js 15 App Router** frontend + Backend-for-Frontend (BFF) API layer with a **local Python 3.13 / FastAPI** deterministic calculation engine backed by **SQLite (WAL mode)**. All browser requests target relative `/api/*` routes on the Next.js server, which proxies to `ENGINE_API_URL` (`http://127.0.0.1:8000`) with zero CORS exposure.

```text
Browser (React 19 + Recharts)     Next.js 15 Server (BFF + SSR)          FastAPI Engine (Python 3.13)          SQLite WAL
─────────────────────────────     ─────────────────────────────          ────────────────────────────          ──────────
/ (Overview, server blocks)  ──▶  src/lib/layouts.ts + /api/layout/home  GET  /api/v1/health / tariffs    ──▶  tariff_packs
/meter (CSV upload)          ──▶  POST /api/meter/analyze (FormData) ──▶ POST /api/v1/meter/analyze       ──▶  meter_uploads, meter_readings
/optimizer (ToD loads)       ──▶  POST /api/optimize/schedule        ──▶ POST /api/v1/optimize/schedule   ──▶  analysis_runs
/solar (Solar + battery ROI) ──▶  POST /api/solar/simulate           ──▶ POST /api/v1/solar/simulate      ──▶  analysis_runs
/advisory (EN/HI/KN/MR)      ──▶  POST /api/ai/advisory              ──▶ POST /api/v1/advisory/brief      ──▶  advisory_briefs (firewall)
/evidence/[id] (Pack + SHA)  ──▶  GET  /api/evidence-packs/[id]      ──▶ GET  /api/v1/evidence-packs/{id} ──▶  evidence_packs
Download HTML / Markdown     ──▶  GET  /api/evidence-packs/[id]/export ▶ GET  /api/v1/evidence-packs/{id}/export
Header "Load 7-Day Demo"     ──▶  POST /api/demo/load                ──▶ POST /api/v1/demo/load           ──▶  all tables + pack_hash
```

## Design Patterns

| Pattern | Implementation |
|---|---|
| Server-driven UI | `src/lib/blocks.ts` defines typed block unions (`warning_notice`, `hero_demo`, `kpi_strip`, `module_cards`, `evidence_summary`); `src/lib/layouts.ts` builds the layout; `src/components/blocks.tsx` renders it (`/api/layout/home` exposes the same JSON). |
| BFF proxy boundary | Browser code calls only relative `/api/*` paths. `src/lib/http.ts` centralizes server-side proxy calls to `ENGINE_API_URL`, error forwarding, and timeout handling. |
| Radical provenance | Every numeric metric displays `<ProvenanceBadge tag="VERIFIED\|COMPUTED\|ESTIMATE\|USER_INPUT" source="..." />` tied directly to engine metadata. |
| In-memory PII stripping | `meter_ingestion.py` drops PII CSV columns before returning rows or writing to SQLite; `storage.py` recursively rejects forbidden PII keys on persisted JSON payloads. |
| Cryptographic EvidencePack | `evidence_pack.py` canonicalizes computation outputs and computes a SHA-256 `pack_hash` that anchors every advisory brief and exported report. |
| Unicode numeric firewall | `verify_advisory_numbers()` normalizes Devanagari/Kannada/ASCII digits and verifies every numeric token in `EN`/`HI`/`KN`/`MR` advisory briefs against the grounded `EvidencePack`. Fails closed to `OFFLINE_TEMPLATE`. |
| Deterministic offline default | Without `GEMINI_API_KEY` (or when `force_offline` is set), briefs run strictly via deterministic offline templates (`provenance_mode: "OFFLINE_TEMPLATE"`). |

## Folder Map

```text
package.json, tsconfig.json, next.config.ts, eslint.config.mjs, postcss.config.mjs, vitest.config.mts
docs/
  ARCHITECTURE.md      system flow, patterns, folder map
  DATABASE.md          SQLite WAL schema, PII rules, backup/reset
  SETUP.md             Windows PowerShell setup, env vars, smoke testing
  archive-spec.md      archived original GridPilot spec
  archive-tasks.md     archived original GridPilot task log
scripts/
  check-setup.ts       checks Node, FastAPI health, fixtures, WAL mode, PII hygiene, GEMINI_API_KEY
  seed.ts              seeds local DB via POST /api/v1/demo/load
public/
  gridpilot-mark.svg   clean SVG brand mark
src/
  app/
    globals.css        Tailwind v4 @theme tokens (light palette: #f7f7f8, #0f9d76, #f97316)
    layout.tsx         Inter font, Providers, sticky Header, footer
    page.tsx           Server-driven overview page
    meter/page.tsx     IS 15959 CSV upload, hourly load profile & anomaly detection
    optimizer/page.tsx Time-of-Day deferrable load scheduler
    solar/page.tsx     Dual unsubsidized/subsidized solar + battery ROI simulator
    advisory/page.tsx  Multilingual (EN/HI/KN/MR) firewall-verified advisory briefs
    evidence/[id]/     EvidencePack SHA-256 inspection + HTML/MD export
    api/               Thin Next.js BFF route handlers proxying FastAPI /api/v1/*
  components/          kebab-case UI components (header, providers, sheet, blocks, domain panels)
  lib/                 config, http, types, schemas (zod), blocks, layouts, api, format + *.test.ts
services/engine/       Python 3.13 deterministic core (12 modules, FastAPI, SQLite WAL, pydantic==2.14.4)
data/
  tariffs/             Versioned placeholder tariff JSON packs (isPlaceholderSample: true)
  policies/            Versioned solar subsidy policy JSON pack
  fixtures/            Synthetic 7-day 15-min IS 15959 meter CSV fixture
tests/                 Pytest suite (42 checks across 11 files)
```
