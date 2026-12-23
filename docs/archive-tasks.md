# GridPilot — Implementation Plan & Atomic Task Breakdown (`tasks.md`)

**Persistence Strategy:** Local-first SQLite (`data/gridpilot.db` in later phases). No GCP/cloud services are scaffolded.  
**Tariff Strategy:** Versioned JSON tariff packs in `/data/tariffs`. All sample packs carry `isPlaceholderSample: true`; no real utility rates are hardcoded in engine code.

---

## Phase 0 — Monorepo Layout & Planning (Done)
- [x] `chore(repo): create monorepo layout (/apps/web, /services/engine, /data/tariffs, /tests)`
  - Verify directory structure matches `spec.md`.
- [x] `docs(plan): add tasks.md breaking Phases 1–4 into atomic, testable commits`
  - Every task maps to a concrete verification check.

---

## Phase 1 — Deterministic Core Engine (`/services/engine`)
*Goal: Pure, deterministic, side-effect-free math core with strict schema validation and provenance envelopes.*

- [x] `feat(engine): initialize Python package & pyproject.toml in /services/engine`
  - Test: `uv sync` / `pytest --version` succeeds in isolated venv (`pydantic>=2.7`, `pytest>=8`).
- [x] `feat(tariffs): add placeholder sample tariff packs flagged isPlaceholderSample: true`
  - Files: `/data/tariffs/sample_residential_placeholder.json`, `/data/tariffs/sample_commercial_tod_placeholder.json`.
  - Test: Schema validator loads both packs and asserts `isPlaceholderSample is True`.
- [x] `feat(engine): implement provenance envelope (VERIFIED | COMPUTED | ESTIMATE | USER_INPUT)`
  - File: `/services/engine/gridpilot_engine/provenance.py`.
  - Test: Every wrapped numeric value records tag, unit, source/formula, and deterministic SHA-256 input hash; rejects invalid tags or missing units.
- [x] `feat(engine): implement TariffSchedule Pydantic v2 schema & JSON pack loader`
  - File: `/services/engine/gridpilot_engine/schemas.py`.
  - Test: Rejects overlapping slabs, gaps in slab continuity, negative rates/charges, invalid ToD hour ranges (0–23), and missing source metadata.
- [x] `feat(engine): implement progressive slab billing calculator`
  - File: `/services/engine/gridpilot_engine/slab_calculator.py`.
  - Test: Verifies slab monotonicity, exact slab-boundary continuity, zero-negative bounds, fixed charge/fuel surcharge/tax math, energy conservation (`sum(slab.kwh) == billed_kwh`), and wrapped provenance outputs.
- [x] `feat(engine): implement constraint-based ToD load optimizer`
  - File: `/services/engine/gridpilot_engine/tod_optimizer.py`.
  - Test: Verifies strict energy conservation (`sum(scheduled_hourly_kwh) == total_kwh` and per-appliance kWh match), user window enforcement, max hourly grid-cap constraint, non-negative savings vs. baseline, and provenance-tagged result.
- [x] `test(engine): add comprehensive pytest suite in /tests`
  - Files: `/tests/test_schemas.py`, `/tests/test_slab_calculator.py`, `/tests/test_tod_optimizer.py`, `/tests/test_provenance.py`.
  - Test: `pytest` passes with 100% pass rate on monotonicity, zero-negative bounds, energy conservation, and provenance invariants.

---

## Phase 2 — Ingestion, Anomaly Detection, Solar ROI & Local SQLite Persistence
*Goal: Turn raw bills, CSV meter exports, and roof inputs into a persisted, auditable Evidence Pack.*

- [x] `feat(storage): add SQLite schema & repository layer (no cloud dependencies)`
  - Tables: `tariff_packs`, `meter_uploads`, `meter_readings`, `analysis_runs`, `evidence_packs` (WAL mode, foreign keys ON, parameterized queries, PII rejection).
  - Test: In-memory & file SQLite round-trip CRUD tests (`test_storage.py`).
- [x] `feat(ingest): implement CSV meter export & privacy sanitizer`
  - Supports 15/30/60-min intervals, optional `kvah`/`power_factor`/`export_kwh`, `interval_end`/`interval_start` convention, PII stripping.
  - Test: 7-day 15-min IS 15959-style fixture + validation error tests (`test_meter_ingestion.py`).
- [x] `feat(engine): implement deterministic load & tariff anomaly detector`
  - Detects overnight baseload drift (01:00–04:00), peak-window concentration, low power factor (<0.90), and weekday/weekend step changes.
  - Test: Fixture anomaly detection & ranking tests (`test_anomaly_detector.py`).
- [x] `feat(engine): implement rooftop solar + battery ROI & sensitivity calculator`
  - Versioned `data/policies/solar_subsidy_sample.json`, dual unsubsidized/subsidized 25-year curves across conservative/base/optimistic bands, ToD energy-only multiplier, `ESTIMATE` assumption ranges.
  - Test: Subsidy tier caps, GHS/RWA rules, ToD multiplier, and dual-view payback tests (`test_solar_roi.py`).
- [x] `feat(engine): assemble immutable EvidencePack builder & numeric firewall verifier`
  - Combines bill, anomalies, ToD shift plan, and solar ROI with unified provenance ledger, `allowed_numbers`, SHA-256 `pack_hash`, and `verify_advisory_numbers`.
  - Test: Grounded pass, date/bullet ignore, and hallucinated number rejection tests (`test_evidence_pack.py`).

---

## Phase 3 — Local API & Grounded Multilingual Advisory Service
*Goal: Expose the deterministic engine and generate strictly grounded action briefs (EN / HI / KN / MR).*

- [x] `feat(api): add FastAPI local service exposing /api/v1/* endpoints`
  - Uses local SQLite (`GRIDPILOT_DB_PATH`, default `data/gridpilot.db`), localhost CORS, 10 MB CSV cap, and `/api/v1/demo/load`.
  - Test: `TestClient` contract tests for all 11 endpoints, PII stripping, 400/413 rejections (`tests/test_api.py`).
- [x] `feat(advisory): build EvidencePack-only multilingual advisory service & numeric firewall`
  - Locales: `en`, `hi`, `kn`, `mr`; Unicode digit normalization + Indian/Western grouping + currency-adjacent year protection (`tests/test_advisory_firewall.py`).
  - Optional `google-genai` extra with retry feedback loop and SQLite `advisory_briefs` table.
- [x] `feat(advisory): add deterministic template fallback brief generator`
  - Produces firewall-verified EN/HI/KN/MR briefs with `provenance_mode="OFFLINE_TEMPLATE"` when `GEMINI_API_KEY` is unset.
  - Test: Parametrized firewall pass across all 4 locales (`test_advisory_firewall.py`).

---

## Phase 4 — Interactive Web Dashboard & Exportable Report (`/apps/web`)
*Goal: Action-first dashboard displaying provenance badges on every metric and exportable savings reports.*

- [x] `chore(web): scaffold Next.js / React + TypeScript + Tailwind + Recharts app in /apps/web`
  - Test: `npm run build` succeeds cleanly (Next.js 15.5.31, zero type/lint errors).
- [x] `feat(web): build reusable <ProvenanceBadge /> component`
  - Renders distinct, accessible badges for `VERIFIED`, `COMPUTED`, `ESTIMATE`, and `USER_INPUT` with source tooltip.
- [x] `feat(web): implement Bill Breakdown & Slab Visualizer views`
  - Placeholder/subsidy warning banner, slab waterfall Recharts chart, marginal vs effective rate, and next-slab cliff proximity.
- [x] `feat(web): implement Smart-Meter CSV Anomaly Inspector, ToD Scheduler & Solar ROI Simulator views`
  - CSV upload (`interval_end`/`interval_start`), overnight 01:00–04:00 chart, editable flexible loads, dual unsubsidized vs subsidized 25-year solar sensitivity curves.
- [x] `feat(web): add grounded Action Plan view (EN/HI/KN/MR) & printable/exportable Savings Report`
  - Language pills, Firewall Verification badge, Download Markdown & Open Printable Report (`@media print`, zero external CDNs).
