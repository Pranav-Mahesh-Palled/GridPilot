"""Local-first SQLite persistence layer for GridPilot (stdlib sqlite3 only).

Privacy guarantee: never stores account numbers, consumer names, or meter serial IDs.
All queries use parameterized bindings, WAL journal mode, and enforced foreign keys.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .provenance import compute_input_hash

DEFAULT_DB_PATH = Path("data/gridpilot.db")

_FORBIDDEN_PII_KEYS = frozenset(
    {
        "consumer_name",
        "customer_name",
        "full_name",
        "consumer_no",
        "consumer_number",
        "account_id",
        "account_no",
        "account_number",
        "meter_serial",
        "meter_serial_id",
        "meter_id",
        "address",
        "phone",
        "mobile",
        "email",
    }
)

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tariff_packs (
    pack_id TEXT NOT NULL,
    version TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    is_placeholder_sample INTEGER NOT NULL CHECK (is_placeholder_sample IN (0, 1)),
    created_at TEXT NOT NULL,
    PRIMARY KEY (pack_id, version)
);

CREATE TABLE IF NOT EXISTS meter_uploads (
    upload_id TEXT PRIMARY KEY,
    interval_minutes INTEGER NOT NULL CHECK (interval_minutes IN (15, 30, 60)),
    timestamp_convention TEXT NOT NULL CHECK (timestamp_convention IN ('interval_end', 'interval_start')),
    row_count INTEGER NOT NULL CHECK (row_count >= 0),
    dropped_pii_columns_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    is_placeholder_sample INTEGER NOT NULL DEFAULT 0 CHECK (is_placeholder_sample IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meter_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id TEXT NOT NULL,
    interval_start TEXT NOT NULL,
    interval_end TEXT NOT NULL,
    kwh REAL NOT NULL CHECK (kwh >= 0.0),
    kvah REAL CHECK (kvah IS NULL OR kvah >= 0.0),
    power_factor REAL CHECK (power_factor IS NULL OR (power_factor >= 0.0 AND power_factor <= 1.0)),
    export_kwh REAL CHECK (export_kwh IS NULL OR export_kwh >= 0.0),
    UNIQUE (upload_id, interval_start),
    FOREIGN KEY (upload_id) REFERENCES meter_uploads (upload_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    run_id TEXT PRIMARY KEY,
    run_type TEXT NOT NULL,
    upload_id TEXT,
    pack_id TEXT,
    pack_version TEXT,
    payload_json TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    is_placeholder_sample INTEGER NOT NULL CHECK (is_placeholder_sample IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (upload_id) REFERENCES meter_uploads (upload_id) ON DELETE SET NULL,
    FOREIGN KEY (pack_id, pack_version) REFERENCES tariff_packs (pack_id, version) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS evidence_packs (
    pack_id TEXT PRIMARY KEY,
    run_id TEXT,
    pack_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    is_placeholder_sample INTEGER NOT NULL CHECK (is_placeholder_sample IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES analysis_runs (run_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS advisory_briefs (
    brief_id TEXT PRIMARY KEY,
    pack_id TEXT NOT NULL,
    language TEXT NOT NULL CHECK (language IN ('en', 'hi', 'kn', 'mr')),
    provenance_mode TEXT NOT NULL CHECK (provenance_mode IN ('GEMINI_GROUNDED', 'OFFLINE_TEMPLATE')),
    firewall_passed INTEGER NOT NULL CHECK (firewall_passed IN (0, 1)),
    firewall_fallback_used INTEGER NOT NULL CHECK (firewall_fallback_used IN (0, 1)),
    attempts_used INTEGER NOT NULL CHECK (attempts_used >= 1),
    payload_json TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (pack_id) REFERENCES evidence_packs (pack_id) ON DELETE CASCADE
);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def _assert_no_pii_keys(obj: Any, path: str = "$") -> None:
    """Recursively reject forbidden PII keys before writing payloads to SQLite."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            norm = str(key).strip().lower()
            if norm in _FORBIDDEN_PII_KEYS:
                raise ValueError(f"Refusing to persist PII field '{key}' at {path}")
            _assert_no_pii_keys(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_pii_keys(item, f"{path}[{idx}]")


class GridPilotStore:
    """Local-first SQLite repository using stdlib sqlite3."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._configure_and_migrate()

    def _configure_and_migrate(self) -> None:
        cur = self._conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON;")
        # WAL mode is ignored silently on :memory: databases in SQLite, safe to execute
        cur.execute("PRAGMA journal_mode = WAL;")
        cur.executescript(_SCHEMA_SQL)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "GridPilotStore":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def journal_mode(self) -> str:
        row = self._conn.execute("PRAGMA journal_mode;").fetchone()
        return str(row[0]).lower() if row else ""

    def foreign_keys_enabled(self) -> bool:
        row = self._conn.execute("PRAGMA foreign_keys;").fetchone()
        return bool(row[0]) if row else False

    def save_tariff_pack(
        self,
        pack_id: str,
        version: str,
        payload: dict[str, Any],
        *,
        is_placeholder_sample: bool,
    ) -> str:
        _assert_no_pii_keys(payload)
        canonical = _canonical_json(payload)
        input_hash = compute_input_hash(payload)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO tariff_packs
                (pack_id, version, payload_json, input_hash, is_placeholder_sample, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (pack_id, version, canonical, input_hash, int(is_placeholder_sample), _utc_now_iso()),
        )
        self._conn.commit()
        return input_hash

    def get_tariff_pack(self, pack_id: str, version: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM tariff_packs WHERE pack_id = ? AND version = ?",
            (pack_id, version),
        ).fetchone()
        if row is None:
            return None
        return {
            "pack_id": row["pack_id"],
            "version": row["version"],
            "payload": json.loads(row["payload_json"]),
            "input_hash": row["input_hash"],
            "is_placeholder_sample": bool(row["is_placeholder_sample"]),
            "created_at": row["created_at"],
        }

    def save_meter_upload(
        self,
        upload_id: str,
        interval_minutes: int,
        timestamp_convention: str,
        readings: list[dict[str, Any]],
        *,
        dropped_pii_columns: list[str] | tuple[str, ...] = (),
        metadata: dict[str, Any] | None = None,
        is_placeholder_sample: bool = False,
    ) -> str:
        meta = dict(metadata or {})
        _assert_no_pii_keys(meta)
        for reading in readings:
            _assert_no_pii_keys(reading)

        hash_payload = {
            "upload_id": upload_id,
            "interval_minutes": interval_minutes,
            "timestamp_convention": timestamp_convention,
            "readings": readings,
            "metadata": meta,
        }
        input_hash = compute_input_hash(hash_payload)
        created_at = _utc_now_iso()

        with self._conn:
            self._conn.execute(
                """
                INSERT INTO meter_uploads
                    (upload_id, interval_minutes, timestamp_convention, row_count,
                     dropped_pii_columns_json, metadata_json, input_hash,
                     is_placeholder_sample, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    upload_id,
                    interval_minutes,
                    timestamp_convention,
                    len(readings),
                    _canonical_json(list(dropped_pii_columns)),
                    _canonical_json(meta),
                    input_hash,
                    int(is_placeholder_sample),
                    created_at,
                ),
            )
            self._conn.executemany(
                """
                INSERT INTO meter_readings
                    (upload_id, interval_start, interval_end, kwh, kvah, power_factor, export_kwh)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        upload_id,
                        r["interval_start"],
                        r["interval_end"],
                        float(r["kwh"]),
                        None if r.get("kvah") is None else float(r["kvah"]),
                        None if r.get("power_factor") is None else float(r["power_factor"]),
                        None if r.get("export_kwh") is None else float(r["export_kwh"]),
                    )
                    for r in readings
                ],
            )
        return input_hash

    def get_meter_upload(self, upload_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM meter_uploads WHERE upload_id = ?",
            (upload_id,),
        ).fetchone()
        if row is None:
            return None
        reading_rows = self._conn.execute(
            """
            SELECT interval_start, interval_end, kwh, kvah, power_factor, export_kwh
            FROM meter_readings
            WHERE upload_id = ?
            ORDER BY interval_start ASC
            """,
            (upload_id,),
        ).fetchall()
        return {
            "upload_id": row["upload_id"],
            "interval_minutes": row["interval_minutes"],
            "timestamp_convention": row["timestamp_convention"],
            "row_count": row["row_count"],
            "dropped_pii_columns": json.loads(row["dropped_pii_columns_json"]),
            "metadata": json.loads(row["metadata_json"]),
            "input_hash": row["input_hash"],
            "is_placeholder_sample": bool(row["is_placeholder_sample"]),
            "created_at": row["created_at"],
            "readings": [dict(r) for r in reading_rows],
        }

    def save_analysis_run(
        self,
        run_id: str,
        run_type: str,
        payload: dict[str, Any],
        *,
        is_placeholder_sample: bool,
        upload_id: str | None = None,
        pack_id: str | None = None,
        pack_version: str | None = None,
    ) -> str:
        _assert_no_pii_keys(payload)
        canonical = _canonical_json(payload)
        input_hash = compute_input_hash(payload)
        self._conn.execute(
            """
            INSERT INTO analysis_runs
                (run_id, run_type, upload_id, pack_id, pack_version, payload_json,
                 input_hash, is_placeholder_sample, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                run_type,
                upload_id,
                pack_id,
                pack_version,
                canonical,
                input_hash,
                int(is_placeholder_sample),
                _utc_now_iso(),
            ),
        )
        self._conn.commit()
        return input_hash

    def get_analysis_run(self, run_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM analysis_runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "run_id": row["run_id"],
            "run_type": row["run_type"],
            "upload_id": row["upload_id"],
            "pack_id": row["pack_id"],
            "pack_version": row["pack_version"],
            "payload": json.loads(row["payload_json"]),
            "input_hash": row["input_hash"],
            "is_placeholder_sample": bool(row["is_placeholder_sample"]),
            "created_at": row["created_at"],
        }

    def save_evidence_pack(
        self,
        pack_id: str,
        pack_hash: str,
        payload: dict[str, Any],
        *,
        is_placeholder_sample: bool,
        run_id: str | None = None,
    ) -> str:
        _assert_no_pii_keys(payload)
        canonical = _canonical_json(payload)
        input_hash = compute_input_hash(payload)
        self._conn.execute(
            """
            INSERT INTO evidence_packs
                (pack_id, run_id, pack_hash, payload_json, input_hash,
                 is_placeholder_sample, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pack_id,
                run_id,
                pack_hash,
                canonical,
                input_hash,
                int(is_placeholder_sample),
                _utc_now_iso(),
            ),
        )
        self._conn.commit()
        return input_hash

    def list_evidence_packs(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT pack_id, run_id, pack_hash, input_hash, is_placeholder_sample, created_at
            FROM evidence_packs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            {
                "pack_id": r["pack_id"],
                "run_id": r["run_id"],
                "pack_hash": r["pack_hash"],
                "input_hash": r["input_hash"],
                "is_placeholder_sample": bool(r["is_placeholder_sample"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_evidence_pack(self, pack_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM evidence_packs WHERE pack_id = ?",
            (pack_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "pack_id": row["pack_id"],
            "run_id": row["run_id"],
            "pack_hash": row["pack_hash"],
            "payload": json.loads(row["payload_json"]),
            "input_hash": row["input_hash"],
            "is_placeholder_sample": bool(row["is_placeholder_sample"]),
            "created_at": row["created_at"],
        }

    def save_advisory_brief(
        self,
        brief_id: str,
        pack_id: str,
        language: str,
        provenance_mode: str,
        *,
        firewall_passed: bool,
        firewall_fallback_used: bool,
        attempts_used: int,
        payload: dict[str, Any],
    ) -> str:
        _assert_no_pii_keys(payload)
        canonical = _canonical_json(payload)
        input_hash = compute_input_hash(payload)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO advisory_briefs
                    (brief_id, pack_id, language, provenance_mode, firewall_passed,
                     firewall_fallback_used, attempts_used, payload_json, input_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    brief_id,
                    pack_id,
                    language,
                    provenance_mode,
                    int(firewall_passed),
                    int(firewall_fallback_used),
                    attempts_used,
                    canonical,
                    input_hash,
                    _utc_now_iso(),
                ),
            )
            self._conn.commit()
        return input_hash

    def list_advisory_briefs(self, pack_id: str, language: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if language:
                rows = self._conn.execute(
                    """
                    SELECT brief_id, pack_id, language, provenance_mode, firewall_passed,
                           firewall_fallback_used, attempts_used, payload_json, input_hash, created_at
                    FROM advisory_briefs
                    WHERE pack_id = ? AND language = ?
                    ORDER BY created_at DESC
                    """,
                    (pack_id, language),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    """
                    SELECT brief_id, pack_id, language, provenance_mode, firewall_passed,
                           firewall_fallback_used, attempts_used, payload_json, input_hash, created_at
                    FROM advisory_briefs
                    WHERE pack_id = ?
                    ORDER BY created_at DESC
                    """,
                    (pack_id,),
                ).fetchall()
        return [
            {
                "brief_id": r["brief_id"],
                "pack_id": r["pack_id"],
                "language": r["language"],
                "provenance_mode": r["provenance_mode"],
                "firewall_passed": bool(r["firewall_passed"]),
                "firewall_fallback_used": bool(r["firewall_fallback_used"]),
                "attempts_used": r["attempts_used"],
                "payload": json.loads(r["payload_json"]),
                "input_hash": r["input_hash"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
