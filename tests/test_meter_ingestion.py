"""Unit tests for smart-meter CSV parser and PII sanitizer."""

from pathlib import Path

import pytest

from gridpilot_engine import MeterIngestionError, parse_meter_csv, parse_meter_csv_file

FIXTURE = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "sample_meter_7d_15min.csv"


def test_parse_7d_15min_fixture_strips_pii_and_respects_interval_end():
    result = parse_meter_csv_file(FIXTURE, timestamp_convention="interval_end")
    assert result.interval_minutes == 15
    assert result.timestamp_convention == "interval_end"
    assert len(result.readings) == 7 * 96
    assert set(result.dropped_pii_columns) == {"consumer_name", "meter_serial", "account_id"}

    # First block ends at 00:15 -> starts at 00:00
    assert result.readings[0].interval_start.strftime("%Y-%m-%d %H:%M") == "2026-12-01 00:00"
    assert result.readings[0].interval_end.strftime("%Y-%m-%d %H:%M") == "2026-12-01 00:15"

    # Final block of day 1 ends at 2026-12-02 00:00 -> belongs to 2026-12-01 [23:45, 00:00)
    day1_last = result.readings[95]
    assert day1_last.interval_start.strftime("%Y-%m-%d %H:%M") == "2026-12-01 23:45"
    assert day1_last.interval_end.strftime("%Y-%m-%d %H:%M") == "2026-12-02 00:00"


def test_interval_start_convention_30min_and_60min():
    csv_30 = "timestamp,kwh\n2026-12-01 00:00,0.5\n2026-12-01 00:30,0.6\n"
    res30 = parse_meter_csv(csv_30, timestamp_convention="interval_start")
    assert res30.interval_minutes == 30
    assert res30.readings[0].interval_start.hour == 0
    assert res30.readings[0].interval_end.minute == 30

    csv_60 = "timestamp,kwh\n2026-12-01 00:00,1.2\n2026-12-01 01:00,1.4\n"
    res60 = parse_meter_csv(csv_60, timestamp_convention="interval_start")
    assert res60.interval_minutes == 60
    assert res60.total_kwh == pytest.approx(2.6, abs=1e-6)


def test_rejects_negative_duplicate_unparseable_and_missing_columns():
    with pytest.raises(MeterIngestionError) as exc_neg:
        parse_meter_csv("timestamp,kwh\n2026-12-01 00:15,-0.5\n2026-12-01 00:30,0.5\n")
    assert any(e.code == "negative_consumption" for e in exc_neg.value.errors)

    with pytest.raises(MeterIngestionError) as exc_dup:
        parse_meter_csv("timestamp,kwh\n2026-12-01 00:15,0.5\n2026-12-01 00:15,0.6\n")
    assert any(e.code == "duplicate_timestamp" for e in exc_dup.value.errors)

    with pytest.raises(MeterIngestionError) as exc_bad:
        parse_meter_csv("timestamp,kwh\nnot-a-date,0.5\n2026-12-01 00:30,abc\n")
    codes = {e.code for e in exc_bad.value.errors}
    assert "invalid_timestamp" in codes
    assert "invalid_number" in codes

    with pytest.raises(MeterIngestionError) as exc_missing:
        parse_meter_csv("foo,bar\n1,2\n")
    assert all(e.code == "missing_column" for e in exc_missing.value.errors)
