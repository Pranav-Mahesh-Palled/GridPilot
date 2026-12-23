# Database (SQLite WAL)

GridPilot uses **local SQLite** via Python's stdlib `sqlite3` in **Write-Ahead Logging (`WAL`)** mode — zero cloud SDKs, zero external database servers, zero Docker required.

Default path: `data/gridpilot.db` (override with `GRIDPILOT_DB_PATH`).

## Schema Tables

Created automatically by `GridPilotStore` in `services/engine/gridpilot_engine/storage.py`:

| Table | Purpose |
|---|---|
| `tariff_packs` | Versioned tariff JSON packs (`isPlaceholderSample` flag preserved). |
| `meter_uploads` | Metadata for uploaded IS 15959 CSVs (interval length, timestamp convention, row count, dropped PII column names). |
| `meter_readings` | Sanitized interval readings (`kWh`, timestamp, optional power factor). Zero PII columns stored. |
| `analysis_runs` | Deterministic outputs from bill calculations, ToD optimizations, and solar + battery ROI simulations. |
| `evidence_packs` | Canonical JSON snapshots paired with their SHA-256 `pack_hash`. |
| `advisory_briefs` | Generated `EN`/`HI`/`KN`/`MR` briefs with `provenance_mode` (`GEMINI_GROUNDED` or `OFFLINE_TEMPLATE`) and numeric firewall verification status. |

## Privacy & Recursive PII Guard

GridPilot enforces PII hygiene in two independent layers:

1. **In-memory CSV stripping (`meter_ingestion.py`):** Known PII columns (`name`, `consumer_name`, `consumer_no`, `account_id`, `meter_serial`, `address`, `phone`, `email`, etc.) are dropped before rows are returned or written to SQLite. Only the column *names* are recorded in `dropped_pii_columns`.
2. **Recursive DB key blocking (`storage.py`):** Every JSON payload persisted through `GridPilotStore` is recursively walked and rejected if any forbidden PII key (`consumer_name`, `customer_name`, `full_name`, `account_id`, `account_no`, `meter_serial`, `address`, `phone`, `mobile`, `email`) is present. Domain labels such as `todWindows[].name` are permitted.

## Seeding

```powershell
# With FastAPI engine running on http://127.0.0.1:8000:
npm run db:seed
```

This calls `POST /api/v1/demo/load`, loading the synthetic 7-day 15-minute IS 15959 fixture (`data/fixtures/sample_meter_7d_15min.csv`), placeholder tariff packs, deferrable demo loads, dual solar ROI bands, and a verifiable `EvidencePack`.

## Backup & Reset

- **Backup:** Stop the FastAPI engine (or checkpoint WAL) and copy `data/gridpilot.db`.
- **Reset:** Stop the FastAPI engine and delete `data/gridpilot.db`, `data/gridpilot.db-wal`, and `data/gridpilot.db-shm`. Restarting the engine recreates an empty schema automatically; run `npm run db:seed` to reload the demo fixture.
- **Git hygiene:** `.gitignore` ignores `data/gridpilot.db*`, `*.db-wal`, and `*.db-shm`. Never commit live meter databases.
