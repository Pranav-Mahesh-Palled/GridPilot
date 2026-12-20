"""Smart-meter CSV parser and privacy sanitizer (15/30/60-min intervals)."""

from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .provenance import compute_input_hash

TimestampConvention = Literal["interval_end", "interval_start"]

PII_COLUMN_NAMES = frozenset(
    {
        "name",
        "consumer_name",
        "consumer_no",
        "consumer_number",
        "account_id",
        "account_no",
        "account_number",
        "meter_serial",
        "meter_serial_id",
        "address",
        "phone",
        "email",
    }
)

_TIMESTAMP_ALIASES = ("timestamp", "ts", "datetime", "date_time", "interval_ts", "time")
_KWH_ALIASES = ("kwh", "import_kwh", "energy_kwh", "consumption_kwh")
_KVAH_ALIASES = ("kvah", "import_kvah", "apparent_kvah")
_PF_ALIASES = ("power_factor", "pf")
_EXPORT_ALIASES = ("export_kwh", "solar_export_kwh", "feed_in_kwh")

_TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
)


class IngestionIssue(BaseModel):
    """Structured error entry produced during CSV validation."""

    model_config = ConfigDict(frozen=True)

    row_number: int | None = None
    column: str | None = None
    code: str
    message: str


class MeterIngestionError(ValueError):
    """Raised when smart-meter CSV parsing fails validation."""

    def __init__(self, message: str, errors: list[IngestionIssue]) -> None:
        super().__init__(message)
        self.errors = tuple(errors)


class MeterReading(BaseModel):
    """Normalized, PII-free smart-meter interval reading."""

    model_config = ConfigDict(frozen=True)

    interval_start: datetime
    interval_end: datetime
    kwh: float = Field(..., ge=0.0)
    kvah: float | None = Field(default=None, ge=0.0)
    power_factor: float | None = Field(default=None, ge=0.0, le=1.0)
    export_kwh: float | None = Field(default=None, ge=0.0)

    def to_storage_dict(self) -> dict[str, object]:
        return {
            "interval_start": self.interval_start.isoformat(timespec="minutes"),
            "interval_end": self.interval_end.isoformat(timespec="minutes"),
            "kwh": self.kwh,
            "kvah": self.kvah,
            "power_factor": self.power_factor,
            "export_kwh": self.export_kwh,
        }


class MeterIngestionResult(BaseModel):
    """Validated, privacy-sanitized meter import frame and audit metadata."""

    model_config = ConfigDict(frozen=True)

    interval_minutes: Literal[15, 30, 60]
    timestamp_convention: TimestampConvention
    readings: tuple[MeterReading, ...]
    dropped_pii_columns: tuple[str, ...]
    ignored_extra_columns: tuple[str, ...]
    total_kwh: float = Field(..., ge=0.0)
    total_export_kwh: float = Field(..., ge=0.0)
    start_time: datetime
    end_time: datetime
    input_hash: str = Field(..., min_length=64, max_length=64)


def _find_column(normalized_headers: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    for alias in aliases:
        if alias in normalized_headers:
            return normalized_headers[alias]
    return None


def _parse_timestamp(raw: str) -> datetime:
    text = raw.strip()
    if not text:
        raise ValueError("empty timestamp")
    try:
        dt = datetime.fromisoformat(text)
        return dt.replace(tzinfo=None)
    except ValueError:
        pass
    for fmt in _TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError(f"unrecognized timestamp format: '{text}'")


def _parse_optional_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = raw.strip()
    if text == "":
        return None
    return float(text)


def _infer_interval_minutes(timestamps: list[datetime]) -> Literal[15, 30, 60]:
    diffs = Counter(
        int((b - a).total_seconds() // 60)
        for a, b in zip(timestamps, timestamps[1:])
        if b > a
    )
    if not diffs:
        raise MeterIngestionError(
            "Unable to infer interval length; at least two distinct increasing timestamps are required.",
            [IngestionIssue(code="insufficient_rows", message="Need >= 2 rows to infer interval_minutes")],
        )
    mode_minutes, _ = diffs.most_common(1)[0]
    if mode_minutes not in (15, 30, 60):
        raise MeterIngestionError(
            f"Unsupported meter interval {mode_minutes} minutes; expected 15, 30, or 60.",
            [IngestionIssue(code="unsupported_interval", message=f"Inferred {mode_minutes} min")],
        )
    return mode_minutes  # type: ignore[return-value]


def parse_meter_csv(
    content: str,
    *,
    timestamp_convention: TimestampConvention = "interval_end",
    interval_minutes: Literal[15, 30, 60] | None = None,
) -> MeterIngestionResult:
    """Parse and sanitize a smart-meter CSV string.

    - Drops known PII columns immediately and records their names in dropped_pii_columns.
    - Handles IS 15959-style `interval_end` convention (where 00:00 belongs to the previous
      day's final block, e.g. [23:45, 00:00)) or `interval_start`.
    - Raises MeterIngestionError with structured issues on invalid input.
    """
    if timestamp_convention not in ("interval_end", "interval_start"):
        raise ValueError(f"Unsupported timestamp_convention: {timestamp_convention}")

    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise MeterIngestionError(
            "CSV file is empty or missing header row.",
            [IngestionIssue(row_number=1, code="missing_header", message="No CSV header found")],
        )

    raw_headers = [h for h in reader.fieldnames if h is not None]
    normalized_headers = {h.strip().lower(): h for h in raw_headers}

    # Drop PII columns before touching any row values
    dropped_pii: list[str] = []
    safe_headers: dict[str, str] = {}
    for norm, orig in normalized_headers.items():
        if norm in PII_COLUMN_NAMES:
            dropped_pii.append(orig)
        else:
            safe_headers[norm] = orig

    ts_col = _find_column(safe_headers, _TIMESTAMP_ALIASES)
    kwh_col = _find_column(safe_headers, _KWH_ALIASES)
    kvah_col = _find_column(safe_headers, _KVAH_ALIASES)
    pf_col = _find_column(safe_headers, _PF_ALIASES)
    export_col = _find_column(safe_headers, _EXPORT_ALIASES)

    missing_issues: list[IngestionIssue] = []
    if ts_col is None:
        missing_issues.append(
            IngestionIssue(row_number=1, column="timestamp", code="missing_column", message="Required timestamp column missing")
        )
    if kwh_col is None:
        missing_issues.append(
            IngestionIssue(row_number=1, column="kwh", code="missing_column", message="Required kwh column missing")
        )
    if missing_issues:
        raise MeterIngestionError("CSV missing required columns.", missing_issues)

    used_cols = {c for c in (ts_col, kwh_col, kvah_col, pf_col, export_col) if c is not None}
    ignored_extra = sorted(orig for orig in safe_headers.values() if orig not in used_cols)

    errors: list[IngestionIssue] = []
    parsed_rows: list[tuple[datetime, float, float | None, float | None, float | None]] = []
    seen_timestamps: dict[datetime, int] = {}

    for row_idx, row in enumerate(reader, start=2):
        # Timestamp
        raw_ts = row.get(ts_col)  # type: ignore[arg-type]
        try:
            ts = _parse_timestamp("" if raw_ts is None else raw_ts)
        except ValueError as exc:
            errors.append(IngestionIssue(row_number=row_idx, column=ts_col, code="invalid_timestamp", message=str(exc)))
            continue

        if ts in seen_timestamps:
            errors.append(
                IngestionIssue(
                    row_number=row_idx,
                    column=ts_col,
                    code="duplicate_timestamp",
                    message=f"Duplicate timestamp {ts.isoformat()} (first seen at row {seen_timestamps[ts]})",
                )
            )
            continue
        seen_timestamps[ts] = row_idx

        # Consumption kWh
        raw_kwh = row.get(kwh_col)  # type: ignore[arg-type]
        try:
            kwh_val = _parse_optional_float(raw_kwh)
            if kwh_val is None:
                raise ValueError("empty kwh value")
        except ValueError as exc:
            errors.append(IngestionIssue(row_number=row_idx, column=kwh_col, code="invalid_number", message=str(exc)))
            continue

        if kwh_val < 0.0:
            errors.append(
                IngestionIssue(
                    row_number=row_idx,
                    column=kwh_col,
                    code="negative_consumption",
                    message=f"Consumption kWh must be non-negative, got {kwh_val}",
                )
            )
            continue

        # Optional columns
        kvah_val: float | None = None
        if kvah_col is not None:
            try:
                kvah_val = _parse_optional_float(row.get(kvah_col))
                if kvah_val is not None and kvah_val < 0.0:
                    errors.append(
                        IngestionIssue(
                            row_number=row_idx,
                            column=kvah_col,
                            code="negative_kvah",
                            message=f"kVAh must be non-negative, got {kvah_val}",
                        )
                    )
                    continue
            except ValueError as exc:
                errors.append(IngestionIssue(row_number=row_idx, column=kvah_col, code="invalid_number", message=str(exc)))
                continue

        pf_val: float | None = None
        if pf_col is not None:
            try:
                pf_val = _parse_optional_float(row.get(pf_col))
                if pf_val is not None and not (0.0 <= pf_val <= 1.0):
                    errors.append(
                        IngestionIssue(
                            row_number=row_idx,
                            column=pf_col,
                            code="invalid_power_factor",
                            message=f"Power factor must be in [0, 1], got {pf_val}",
                        )
                    )
                    continue
            except ValueError as exc:
                errors.append(IngestionIssue(row_number=row_idx, column=pf_col, code="invalid_number", message=str(exc)))
                continue

        export_val: float | None = None
        if export_col is not None:
            try:
                export_val = _parse_optional_float(row.get(export_col))
                if export_val is not None and export_val < 0.0:
                    errors.append(
                        IngestionIssue(
                            row_number=row_idx,
                            column=export_col,
                            code="negative_export",
                            message=f"export_kwh must be non-negative, got {export_val}",
                        )
                    )
                    continue
            except ValueError as exc:
                errors.append(IngestionIssue(row_number=row_idx, column=export_col, code="invalid_number", message=str(exc)))
                continue

        parsed_rows.append((ts, kwh_val, kvah_val, pf_val, export_val))

    if errors:
        raise MeterIngestionError(f"CSV validation failed with {len(errors)} error(s).", errors)

    if not parsed_rows:
        raise MeterIngestionError(
            "CSV contains no data rows.",
            [IngestionIssue(code="empty_data", message="No valid meter reading rows found")],
        )

    parsed_rows.sort(key=lambda r: r[0])
    resolved_interval = interval_minutes or _infer_interval_minutes([r[0] for r in parsed_rows])
    delta = timedelta(minutes=resolved_interval)

    readings: list[MeterReading] = []
    for ts, kwh_val, kvah_val, pf_val, export_val in parsed_rows:
        if timestamp_convention == "interval_end":
            # In IS 15959-style logs, timestamp 00:00 ends the final block of the previous day [23:45, 00:00)
            block_start = ts - delta
            block_end = ts
        else:
            block_start = ts
            block_end = ts + delta

        readings.append(
            MeterReading(
                interval_start=block_start,
                interval_end=block_end,
                kwh=round(kwh_val, 6),
                kvah=None if kvah_val is None else round(kvah_val, 6),
                power_factor=None if pf_val is None else round(pf_val, 6),
                export_kwh=None if export_val is None else round(export_val, 6),
            )
        )

    total_kwh = round(sum(r.kwh for r in readings), 6)
    total_export_kwh = round(sum(r.export_kwh or 0.0 for r in readings), 6)
    digest = compute_input_hash(
        {
            "interval_minutes": resolved_interval,
            "timestamp_convention": timestamp_convention,
            "readings": [r.to_storage_dict() for r in readings],
        }
    )

    return MeterIngestionResult(
        interval_minutes=resolved_interval,
        timestamp_convention=timestamp_convention,
        readings=tuple(readings),
        dropped_pii_columns=tuple(dropped_pii),
        ignored_extra_columns=tuple(ignored_extra),
        total_kwh=total_kwh,
        total_export_kwh=total_export_kwh,
        start_time=readings[0].interval_start,
        end_time=readings[-1].interval_end,
        input_hash=digest,
    )


def parse_meter_csv_file(
    path: str | Path,
    *,
    timestamp_convention: TimestampConvention = "interval_end",
    interval_minutes: Literal[15, 30, 60] | None = None,
) -> MeterIngestionResult:
    """Read and sanitize a smart-meter CSV file from disk."""
    content = Path(path).read_text(encoding="utf-8")
    return parse_meter_csv(
        content,
        timestamp_convention=timestamp_convention,
        interval_minutes=interval_minutes,
    )
